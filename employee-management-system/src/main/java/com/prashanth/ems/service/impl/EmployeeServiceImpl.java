package com.prashanth.ems.service.impl;

import com.prashanth.ems.exception.ResourceNotFoundException;
import com.prashanth.ems.model.Employee;
import com.prashanth.ems.repository.EmployeeRepository;
import com.prashanth.ems.service.EmployeeService;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.List;

/**
 * Default implementation of EmployeeService backed by JPA.
 */
@Service
@Transactional
public class EmployeeServiceImpl implements EmployeeService {

    private final EmployeeRepository employeeRepository;

    public EmployeeServiceImpl(EmployeeRepository employeeRepository) {
        this.employeeRepository = employeeRepository;
    }

    @Override
    @Transactional(readOnly = true)
    public List<Employee> getAllEmployees() {
        return employeeRepository.findAll();
    }

    @Override
    @Transactional(readOnly = true)
    public Employee getEmployeeById(Long id) {
        return employeeRepository.findById(id)
                .orElseThrow(() -> new ResourceNotFoundException(
                        "Employee not found with id: " + id));
    }

    @Override
    public Employee createEmployee(Employee employee) {
        // Force insert by clearing any caller-supplied id.
        employee.setId(null);
        return employeeRepository.save(employee);
    }

    @Override
    public Employee updateEmployee(Long id, Employee incoming) {
        Employee existing = getEmployeeById(id);
        existing.setFirstName(incoming.getFirstName());
        existing.setLastName(incoming.getLastName());
        existing.setEmail(incoming.getEmail());
        existing.setDepartment(incoming.getDepartment());
        existing.setSalary(incoming.getSalary());
        return employeeRepository.save(existing);
    }

    @Override
    public void deleteEmployee(Long id) {
        Employee existing = getEmployeeById(id);
        employeeRepository.delete(existing);
    }
}
