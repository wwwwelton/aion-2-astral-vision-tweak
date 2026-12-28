"""Lint do conteúdo dos perfis: os testes do instalador não olhavam os .ini/.txt publicados."""
import re
import subprocess
import unittest
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parent
# Chaves que não existem na Unreal nem no cliente: não devem voltar aos arquivos de opção.
INVENTED_KEYS = {
    "ballowmovementwhilecasting", "bcancelmovementonskillcast", "bcancelcastingonmovement",
    "benableanimationlock", "bprioritizemovementinput", "bresumemovementaftercasting",
}


def _files(pattern: str) -> list[Path]:
    out = subprocess.run(["git", "ls-files", pattern], cwd=REPO, capture_output=True, text=True, encoding="utf-8")
    names = [line for line in out.stdout.splitlines() if line]
    return [REPO / name for name in names] or sorted(REPO.rglob(pattern.lstrip("*")))


def _keys_by_section(path: Path) -> dict[str, list[str]]:
    sections: dict[str, list[str]] = {}
    current = ""
    for raw in path.read_bytes().decode("utf-8-sig", errors="replace").splitlines():
        line = raw.strip()
        header = re.match(r"^\[(.+?)\]$", line)
        if header:
            current = header.group(1).lower()
        elif line and line[0] not in ";#+-.!" and "=" in line:
            sections.setdefault(current, []).append(line.split("=", 1)[0].strip().lower())
    return sections


class ProfileLintTests(unittest.TestCase):
    def test_no_key_repeated_inside_a_section(self):
        """Chave repetida na mesma seção: só a última vale, e a primeira engana quem lê o perfil."""
        problems = []
        for path in _files("*Engine.ini"):
            for section, keys in _keys_by_section(path).items():
                repeated = sorted(key for key, count in Counter(keys).items() if count > 1)
                if repeated:
                    problems.append(f"{path.relative_to(REPO)} [{section}]: {', '.join(repeated)}")
        self.assertEqual(problems, [])

    def test_no_invented_keys_in_options(self):
        problems = []
        for path in [*_files("*.txt"), *_files("*Engine.ini")]:
            if path.name == "requirements.txt":
                continue
            for keys in _keys_by_section(path).values():
                found = sorted(INVENTED_KEYS.intersection(keys))
                if found:
                    problems.append(f"{path.relative_to(REPO)}: {', '.join(found)}")
        self.assertEqual(problems, [])


if __name__ == "__main__":
    unittest.main()
