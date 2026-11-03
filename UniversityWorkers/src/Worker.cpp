#include "Worker.h"

#include <iostream>
#include <stdexcept>
#include <iomanip>

// Конструктор по умолчанию
Worker::Worker()
    : surnameAndInitials_("Не указано"),
      position_("Не указана"),
      salary_(0.0),
      hireYear_(0) {
}

// Конструктор с именем и должностью
Worker::Worker(
    const std::string& name,
    const std::string& position
)
    : Worker() {
    setSurnameAndInitials(name);
    setPosition(position);
}

// Конструктор со всеми параметрами
Worker::Worker(
    const std::string& name,
    const std::string& position,
    double salary,
    int year
)
    : Worker(name, position) {
    setSalary(salary);
    setHireYear(year);
}

// Деструктор
Worker::~Worker() {
}

// Изменение фамилии и инициалов
void Worker::setSurnameAndInitials(const std::string& name) {
    if (name.empty()) {
        throw std::invalid_argument(
            "Фамилия и инициалы не могут быть пустыми."
        );
    }

    surnameAndInitials_ = name;
}

// Изменение должности
void Worker::setPosition(const std::string& position) {
    if (position.empty()) {
        throw std::invalid_argument(
            "Должность не может быть пустой."
        );
    }

    position_ = position;
}

// Изменение зарплаты
void Worker::setSalary(double salary) {
    if (salary < 0) {
        throw std::invalid_argument(
            "Зарплата не может быть отрицательной."
        );
    }

    salary_ = salary;
}

// Изменение года поступления на работу
void Worker::setHireYear(int year) {
    if (year < 1900 || year > 2100) {
        throw std::invalid_argument(
            "Некорректный год поступления на работу."
        );
    }

    hireYear_ = year;
}

// Получение фамилии и инициалов
std::string Worker::getSurnameAndInitials() const {
    return surnameAndInitials_;
}

// Получение должности
std::string Worker::getPosition() const {
    return position_;
}

// Получение зарплаты
double Worker::getSalary() const {
    return salary_;
}

// Получение года поступления на работу
int Worker::getHireYear() const {
    return hireYear_;
}

// Вывод информации о работнике
void Worker::display() const {
    std::cout << "ФИО: " << surnameAndInitials_ << '\n';
    std::cout << "Должность: " << position_ << '\n';

    std::cout << "Зарплата: "
              << std::fixed << std::setprecision(2)
              << salary_ << " руб.\n";

    std::cout << "Год поступления: " << hireYear_ << '\n';
}

// Расчёт стажа в полных календарных годах
int Worker::experienceAt(int year) const {
    if (hireYear_ == 0 || year < hireYear_) {
        return 0;
    }

    return year - hireYear_;
}

// Проверка превышения заданного стажа
bool Worker::hasExperienceMoreThan(int years, int year) const {
    return experienceAt(year) > years;
}