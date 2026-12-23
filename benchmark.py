
import tempfile
import platform
from pathlib import Path
from time import perf_counter
from statistics import mean
from vcs import Repository

results = {
    "Статус файлов": [],
    "Создание коммита": [],
    "Переключение ветки": [],
    "Восстановление версии": []
}


def measure(name, operation, *args):
    start = perf_counter()
    result = operation(*args)
    results[name].append(perf_counter() - start)
    return result


for i in range(10):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        repo = Repository.init(root)

        for n in range(100):
            (root / f"file_{n}.txt").write_bytes(
                b"A" * 100000
            )

        first = repo.commit("Initial commit")
        repo.create_branch("test")

        (root / "file_0.txt").write_bytes(
            b"B" * 100000
        )

        measure("Статус файлов", repo.status)

        measure(
            "Создание коммита",
            repo.commit, "Update file"
        )

        measure(
            "Переключение ветки",
            repo.checkout, "test"
        )

        repo.checkout("main")

        measure(
            "Восстановление версии",
            repo.restore, first
        )

print("=== Тестирование производительности ===")
print("ОС:", platform.platform())
print("Python:", platform.python_version())
print("Количество файлов: 100")
print("Общий размер: 10 МБ")
print("Количество повторений: 10")
print()

for name, times in results.items():
    print(
        f"{name}: "
        f"среднее {mean(times):.4f} с, "
        f"максимум {max(times):.4f} с"
    )
