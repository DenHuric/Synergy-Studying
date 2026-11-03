#include "Worker.h"

#include <iostream>
#include <vector>
#include <string>
#include <sstream>
#include <limits>
#include <ctime>
#include <stdexcept>
#ifdef _WIN32
#include <windows.h>
#endif

using namespace std;

// Получение текущего календарного года
int getCurrentYear() {
    time_t currentTime = time(nullptr);
    tm* localTime = localtime(&currentTime);

    return 1900 + localTime->tm_year;
}

// Безопасный ввод целого числа
int readInt(const string& message, int minValue, int maxValue) {
    while (true) {
        cout << message;

        string input;
        getline(cin, input);

        stringstream stream(input);
        int value;
        char extra;

        if (stream >> value && !(stream >> extra)) {
            if (value >= minValue && value <= maxValue) {
                return value;
            }
        }

        cout << "Ошибка! Введите целое число от "
             << minValue << " до " << maxValue << ".\n";
    }
}

// Безопасный ввод зарплаты
double readSalary() {
    while (true) {
        cout << "Введите зарплату: ";

        string input;
        getline(cin, input);

        // Поддержка десятичной запятой
        for (char& symbol : input) {
            if (symbol == ',') {
                symbol = '.';
            }
        }

        stringstream stream(input);
        double salary;
        char extra;

        if (stream >> salary &&
            !(stream >> extra) &&
            salary >= 0 &&
            salary <= 1000000000.0) {
            return salary;
        }

        cout << "Ошибка! Введите корректную неотрицательную зарплату.\n";
    }
}

// Безопасный ввод текстового поля
string readText(const string& message) {
    while (true) {
        cout << message;

        string value;
        getline(cin, value);

        if (!value.empty() && value.find_first_not_of(" \t") != string::npos) {
            return value;
        }

        cout << "Ошибка! Поле не может быть пустым.\n";
    }
}

int main() {
#ifdef _WIN32
    SetConsoleOutputCP(65001);
    SetConsoleCP(65001);
#endif    

    cout << "====================================\n";
    cout << "  УЧЕТ РАБОТНИКОВ УНИВЕРСИТЕТА\n";
    cout << "====================================\n\n";

    const int currentYear = getCurrentYear();

    cout << "Текущий год: " << currentYear << "\n\n";

    // Ввод количества работников
    int workerCount = readInt(
        "Введите количество работников (1-1000): ",
        1,
        1000
    );

    // Динамический контейнер
    vector<Worker> workers;

    // Предварительное резервирование памяти
    workers.reserve(workerCount);

    cout << "\n--- ВВОД ДАННЫХ О РАБОТНИКАХ ---\n\n";

    for (int i = 0; i < workerCount; ++i) {
        cout << "Работник №" << i + 1 << "\n";

        string name = readText("Введите фамилию и инициалы: ");
        string position = readText("Введите должность: ");
        double salary = readSalary();

        int hireYear = readInt(
            "Введите год поступления на работу: ",
            1900,
            currentYear
        );

        try {
            Worker worker(name, position, salary, hireYear);

            workers.push_back(worker);

            cout << "Работник успешно добавлен!\n\n";
        }
        catch (const invalid_argument& error) {
            cout << "Ошибка: " << error.what() << "\n";
            cout << "Попробуйте ввести данные снова.\n\n";

            --i;
        }
    }

    // Ввод минимального стажа
    cout << "\n--- ПОИСК РАБОТНИКОВ ---\n\n";

    int minExperience = readInt(
        "Введите минимальный стаж работы: ",
        0,
        currentYear - 1900
    );

    cout << "\nРаботники со стажем более "
         << minExperience << " лет:\n\n";

    bool found = false;

    // Поиск подходящих работников
    for (const Worker& worker : workers) {
        if (worker.hasExperienceMoreThan(minExperience, currentYear)) {
            cout << "------------------------------------\n";

            worker.display();

            cout << "Стаж работы: "
                 << worker.experienceAt(currentYear)
                 << " лет\n";

            found = true;
        }
    }

    cout << "------------------------------------\n";

    if (!found) {
        cout << "Работники с указанным стажем не найдены.\n";
    }

    cout << "\nПрограмма завершена.\n";

    return 0;
}