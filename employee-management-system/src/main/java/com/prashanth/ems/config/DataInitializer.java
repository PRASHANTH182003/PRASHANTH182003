package com.prashanth.ems.config;

import com.prashanth.ems.model.Employee;
import com.prashanth.ems.repository.EmployeeRepository;
import org.springframework.boot.CommandLineRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import java.util.List;

/**
 * Seeds a few sample employees on startup so the UI is not empty
 * the first time the application is launched.
 */
@Configuration
public class DataInitializer {

    @Bean
    CommandLineRunner seedEmployees(EmployeeRepository repo) {
        return args -> {
            if (repo.count() == 0) {
                repo.saveAll(List.of(
                        new Employee("Prashanth", "Kumar",
                                "prashanth.kumar@example.com",
                                "Engineering", 75000.0),
                        new Employee("Aisha", "Sharma",
                                "aisha.sharma@example.com",
                                "Human Resources", 62000.0),
                        new Employee("Rahul", "Verma",
                                "rahul.verma@example.com",
                                "Finance", 81000.0),
                        new Employee("Meera", "Iyer",
                                "meera.iyer@example.com",
                                "Marketing", 58000.0)
                ));
            }
        };
    }
}
