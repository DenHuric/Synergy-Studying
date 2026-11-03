#ifndef WORKER_H
#define WORKER_H

#include <string>

class Worker {
private:
    std::string surnameAndInitials_;
    std::string position_;
    double salary_;
    int hireYear_;

public:
    // Конструктор по умолчанию
    Worker();

    // Конструктор с именем и должностью
    Worker(const std::string& name, const std::string& position);

    // Конструктор со всеми параметрами
    Worker(
        const std::string& name,
        const std::string& position,
        double salary,
        int year
    );

    // Деструктор
    ~Worker();

    // Методы изменения полей
    void setSurnameAndInitials(const std::string& name);
    void setPosition(const std::string& position);
    void setSalary(double salary);
    void setHireYear(int year);

    // Методы получения данных
    std::string getSurnameAndInitials() const;
    std::string getPosition() const;
    double getSalary() const;
    int getHireYear() const;

    // Вывод информации о работнике
    void display() const;

    // Расчёт стажа
    int experienceAt(int year) const;

    // Проверка стажа относительно заданного значения
    bool hasExperienceMoreThan(int years, int year) const;
};

#endif