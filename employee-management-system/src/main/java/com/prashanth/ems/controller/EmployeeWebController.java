package com.prashanth.ems.controller;

import com.prashanth.ems.model.Employee;
import com.prashanth.ems.service.EmployeeService;
import jakarta.validation.Valid;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.validation.BindingResult;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.ModelAttribute;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.servlet.mvc.support.RedirectAttributes;

/**
 * MVC controller backing the Thymeleaf views under /employees/*.
 * Handles list, new-form, edit-form, save and delete flows.
 */
@Controller
@RequestMapping("/employees")
public class EmployeeWebController {

    private final EmployeeService employeeService;

    public EmployeeWebController(EmployeeService employeeService) {
        this.employeeService = employeeService;
    }

    /** Redirect root to /employees for convenience. */
    @GetMapping("/")
    public String rootRedirect() {
        return "redirect:/employees";
    }

    @GetMapping
    public String listEmployees(Model model) {
        model.addAttribute("employees", employeeService.getAllEmployees());
        return "employees/list";
    }

    @GetMapping("/new")
    public String showCreateForm(Model model) {
        model.addAttribute("employee", new Employee());
        model.addAttribute("pageTitle", "Add New Employee");
        return "employees/form";
    }

    @GetMapping("/edit/{id}")
    public String showEditForm(@PathVariable Long id, Model model) {
        model.addAttribute("employee", employeeService.getEmployeeById(id));
        model.addAttribute("pageTitle", "Edit Employee");
        return "employees/form";
    }

    @PostMapping("/save")
    public String saveEmployee(@Valid @ModelAttribute("employee") Employee employee,
                               BindingResult bindingResult,
                               Model model,
                               RedirectAttributes redirectAttributes) {
        if (bindingResult.hasErrors()) {
            model.addAttribute("pageTitle",
                    employee.getId() == null ? "Add New Employee" : "Edit Employee");
            return "employees/form";
        }

        if (employee.getId() == null) {
            employeeService.createEmployee(employee);
            redirectAttributes.addFlashAttribute("flashMessage",
                    "Employee created successfully.");
        } else {
            employeeService.updateEmployee(employee.getId(), employee);
            redirectAttributes.addFlashAttribute("flashMessage",
                    "Employee updated successfully.");
        }
        return "redirect:/employees";
    }

    @GetMapping("/delete/{id}")
    public String deleteEmployee(@PathVariable Long id,
                                 RedirectAttributes redirectAttributes) {
        employeeService.deleteEmployee(id);
        redirectAttributes.addFlashAttribute("flashMessage",
                "Employee deleted successfully.");
        return "redirect:/employees";
    }
}
