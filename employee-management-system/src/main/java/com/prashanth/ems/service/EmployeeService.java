package com.prashanth.ems.service;

import com.prashanth.ems.model.Employee;

import java.util.List;

/**
 * Business-layer contract for employee operations.
 * Controllers depend on this interface, not on the implementation,
 * keeping web and persistence layers decoupled.
 */
public interface EmployeeService {

    List<Employee> getAllEmployees();

    Employee getEmployeeById(Long id);

    Employee createEmployee(Employee employee);

    Employee updateEmployee(Long id, Employee employee);

    void deleteEmployee(Long id);
}
