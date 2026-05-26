# Employee Management System (Spring Boot + Thymeleaf)

A simple but production-style **Employee Management System** built with:

- **Java 17**, **Maven**, **Spring Boot 3.2**
- **Spring MVC** + **Thymeleaf** for server-rendered HTML
- **Spring Data JPA** + **H2 in-memory database**
- **Bean Validation** (jakarta.validation)
- Vanilla **HTML / CSS / JavaScript** for the front end

It exposes both a **REST API** and a **Thymeleaf-based UI** for full
**CRUD** (Create, Read, Update, Delete) on employee records.

---

## Running locally

Requires JDK 17+ and Maven 3.8+.

```bash
mvn spring-boot:run
```

Then open:

| URL                                  | Purpose                |
| ------------------------------------ | ---------------------- |
| http://localhost:8080/employees      | Employee UI (list)     |
| http://localhost:8080/employees/new  | Add employee form      |
| http://localhost:8080/api/employees  | REST API (JSON)        |
| http://localhost:8080/h2-console     | H2 database console    |

H2 console JDBC URL: `jdbc:h2:mem:employeedb`, user `sa`, no password.

---

## REST API

| Method | Endpoint                | Description     |
| ------ | ----------------------- | --------------- |
| GET    | `/api/employees`        | List all        |
| GET    | `/api/employees/{id}`   | Get one         |
| POST   | `/api/employees`        | Create          |
| PUT    | `/api/employees/{id}`   | Update          |
| DELETE | `/api/employees/{id}`   | Delete          |

Example `POST` body:

```json
{
  "firstName": "Prashanth",
  "lastName":  "Kumar",
  "email":     "prashanth@example.com",
  "department":"Engineering",
  "salary":    75000.0
}
```

---

## Project layout

```
employee-management-system/
├── pom.xml
└── src/main/
    ├── java/com/prashanth/ems/
    │   ├── EmployeeManagementApplication.java
    │   ├── config/DataInitializer.java
    │   ├── controller/
    │   │   ├── EmployeeRestController.java
    │   │   ├── EmployeeWebController.java
    │   │   └── HomeController.java
    │   ├── exception/ResourceNotFoundException.java
    │   ├── model/Employee.java
    │   ├── repository/EmployeeRepository.java
    │   └── service/
    │       ├── EmployeeService.java
    │       └── impl/EmployeeServiceImpl.java
    └── resources/
        ├── application.properties
        ├── static/
        │   ├── css/styles.css
        │   └── js/app.js
        └── templates/employees/
            ├── form.html
            └── list.html
```
