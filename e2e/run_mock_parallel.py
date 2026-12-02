"""E2E の mock モードの全件を、compose のプロジェクトを分けて同時に流す実行の道具。

テストのファイルを前回の実測の時間で組に分け、組ごとに別の compose のプロジェクト（別のポート、別のアドレスの範囲、
別の設定のフォルダ）で同時に流す。Python の標準ライブラリだけで動く。

使い方（リポジトリの直下で実行する）:

    python3 e2e/run_mock_parallel.py

既定は 1 つのプロジェクト。``--projects <数>`` で同時に流せるが、この Mac の OrbStack では 2 つ同時に流すと
Docker がコンテナを止められない失敗が出て、時間もほとんど縮まない。
"""

import argparse
import glob
import ipaddress
import os
import subprocess
import sys
import threading
import time
import xml.etree.ElementTree as ElementTree
from typing import Optional

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE_PROJECT = "applab-e2e"
BASE_ENV_FILE = "e2e/env.mock"
RUNS_DIR = ".e2e-runs"
RESULTS_DIR = "e2e/results"
DEFAULT_PROJECTS = 1
MAX_PROJECTS = 4
UNKNOWN_FILE_SECONDS = 300.0
PORT_STEP = 100
SHIFTED_PORTS = (
    "PUBLIC_PORT",
    "APP_PORT_START",
    "APP_PORT_END",
    "ENV_PORT_START",
    "ENV_PORT_END",
    "SMB_PORT",
    "MOCK_AI_PORT",
    "APP_GIT_PORT",
)
SHIFTED_SUBNETS = ("ENV_SUBNET_BASE", "PROD_SUBNET_BASE")
USAGE = f"使い方: python3 e2e/run_mock_parallel.py [--projects <1〜{MAX_PROJECTS} の整数。既定 {DEFAULT_PROJECTS}>]"


class Project:
    """同時に流す 1 つの compose のプロジェクト。

    Attributes:
        number: 1 から数えた番号。
        name: compose のプロジェクト名。
        env_file: compose に渡す env のファイル（リポジトリの直下からの相対パス）。
    """

    def __init__(self, number: int, name: str, env_file: str) -> None:
        self.number = number
        self.name = name
        self.env_file = env_file

    def compose(self, *arguments: str) -> list[str]:
        """このプロジェクトの docker compose のコマンドを組み立てる。"""
        return ["docker", "compose", "-p", self.name, "--env-file", self.env_file, "--profile", "mock", *arguments]


def parse_projects(argv: list[str]) -> Optional[int]:
    """引数から同時に流すプロジェクトの数を読む。正しくなければ None。"""
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--projects", default=str(DEFAULT_PROJECTS))
    try:
        arguments, rest = parser.parse_known_args(argv)
    except SystemExit:
        return None
    if rest:
        return None
    try:
        count = int(arguments.projects)
    except ValueError:
        return None
    return count if 1 <= count <= MAX_PROJECTS else None


def read_env_lines(path: str) -> list[str]:
    """env のファイルを行の一覧で読む。"""
    with open(path, encoding="utf-8") as handle:
        return handle.read().splitlines()


def shift_subnet(value: str, step: int) -> str:
    """アドレスの範囲の 2 つ目の数を step だけ増やす（例: 10.211.0.0/16 → 10.213.0.0/16）。"""
    network = ipaddress.ip_network(value)
    octets = str(network.network_address).split(".")
    octets[1] = str(int(octets[1]) + step)
    return f"{'.'.join(octets)}/{network.prefixlen}"


def project_env_lines(base_lines: list[str], number: int, env_file: str) -> list[str]:
    """k 番目（2 から）のプロジェクトの env のファイルの行を、基の行から作る。

    ポートは (k − 1) × 100 を足し、アドレスの範囲は 2 つ目の数を 2 × (k − 1) 増やし、設定のフォルダと
    セットのアクセストークンの env のファイルをそのプロジェクトのものにする。ほかの行はそのまま写す。
    """
    lines = []
    for line in base_lines:
        key, separator, value = line.partition("=")
        name = key.strip()
        if not separator or line.lstrip().startswith("#"):
            lines.append(line)
        elif name in SHIFTED_PORTS:
            lines.append(f"{name}={int(value) + (number - 1) * PORT_STEP}")
        elif name in SHIFTED_SUBNETS:
            lines.append(f"{name}={shift_subnet(value, 2 * (number - 1))}")
        elif name == "CONFIG_DIR":
            lines.append(f"CONFIG_DIR=./.e2e-config-{number}")
        elif name == "SKILL_SET_TOKEN_ENV_FILE":
            lines.append(f"SKILL_SET_TOKEN_ENV_FILE={env_file}")
        else:
            lines.append(line)
    return lines


def prepare_projects(count: int) -> list[Project]:
    """プロジェクトごとの名前と env のファイルを決め、2 つ目からの env のファイルと設定のフォルダを作る。"""
    projects = [Project(1, BASE_PROJECT, BASE_ENV_FILE)]
    if count > 1:
        os.makedirs(os.path.join(ROOT, RUNS_DIR), exist_ok=True)
        base_lines = read_env_lines(os.path.join(ROOT, BASE_ENV_FILE))
    for number in range(2, count + 1):
        env_file = f"{RUNS_DIR}/env.mock-{number}"
        with open(os.path.join(ROOT, env_file), "w", encoding="utf-8") as handle:
            handle.write("\n".join(project_env_lines(base_lines, number, env_file)) + "\n")
        os.makedirs(os.path.join(ROOT, f".e2e-config-{number}"), exist_ok=True)
        projects.append(Project(number, f"{BASE_PROJECT}-{number}", env_file))
    return projects


def mock_result_files() -> list[str]:
    """前回の mock モードの結果のファイル（e2e.xml と e2e-mock-*.xml）。"""
    files = [os.path.join(ROOT, RESULTS_DIR, "e2e.xml")]
    files += sorted(glob.glob(os.path.join(ROOT, RESULTS_DIR, "e2e-mock-*.xml")))
    return [path for path in files if os.path.isfile(path)]


def file_of_testcase(classname: str) -> Optional[str]:
    """JUnit の testcase の classname から、テストのファイル（e2e/test_*.py）を求める。"""
    for part in classname.split("."):
        if part.startswith("test_"):
            return f"e2e/{part}.py"
    return None


def measured_seconds(result_files: list[str]) -> dict[str, float]:
    """結果のファイルの testcase の時間を、テストのファイルごとに足す。"""
    seconds: dict[str, float] = {}
    for path in result_files:
        try:
            root = ElementTree.parse(path).getroot()
        except (ElementTree.ParseError, OSError):
            continue
        for case in root.iter("testcase"):
            name = file_of_testcase(case.get("classname", ""))
            if name is None:
                continue
            try:
                seconds[name] = seconds.get(name, 0.0) + float(case.get("time", "0") or 0)
            except ValueError:
                continue
    return seconds


def list_test_files() -> list[str]:
    """E2E のテストのファイル（e2e/test_*.py）の一覧。"""
    return sorted(os.path.relpath(path, ROOT) for path in glob.glob(os.path.join(ROOT, "e2e", "test_*.py")))


def split_into_groups(files: list[str], seconds: dict[str, float], count: int) -> list[list[str]]:
    """テストのファイルを、時間の合計が近い count 個の組に分ける。

    時間の長い順に、そのときの合計が最も短い組へ入れる。結果に無いファイルは 300 秒とみなす。
    """
    groups: list[list[str]] = [[] for _ in range(count)]
    totals = [0.0] * count
    for name in sorted(files, key=lambda item: (-seconds.get(item, UNKNOWN_FILE_SECONDS), item)):
        index = totals.index(min(totals))
        groups[index].append(name)
        totals[index] += seconds.get(name, UNKNOWN_FILE_SECONDS)
    return groups


def group_seconds(group: list[str], seconds: dict[str, float]) -> float:
    """組の時間の合計（結果に無いファイルは 300 秒）。"""
    return sum(seconds.get(name, UNKNOWN_FILE_SECONDS) for name in group)


def remove_previous_mock_results() -> None:
    """前回の mock モードの結果を消す（real モードの結果は残す）。"""
    for path in mock_result_files():
        os.remove(path)


def run_group(project: Project, group: list[str], exit_codes: dict[int, int]) -> None:
    """1 つの組の pytest をプロジェクトで実行し、出力をログのファイルに書き、終了コードを覚える。"""
    log_path = os.path.join(ROOT, RUNS_DIR, f"output-{project.number}.log")
    command = project.compose(
        "run",
        "--rm",
        "e2e",
        "pytest",
        *group,
        "-m",
        "not real_only",
        "-p",
        "no:cacheprovider",
        f"--junitxml={RESULTS_DIR}/e2e-mock-{project.number}.xml",
    )
    started = time.monotonic()
    print(f"[{project.name}] 開始: {len(group)} ファイル（ログ: {os.path.relpath(log_path, ROOT)}）", flush=True)
    with open(log_path, "w", encoding="utf-8") as log:
        code = subprocess.call(command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT)
    exit_codes[project.number] = code
    minutes = (time.monotonic() - started) / 60
    result = "成功" if code == 0 else f"失敗（終了コード {code}）"
    print(f"[{project.name}] 終了: {result}、{minutes:.1f} 分", flush=True)


def main(argv: list[str]) -> int:
    """引数を読み、組に分けて同時に流し、すべての組が通れば 0、どれかが落ちれば 1 を返す。"""
    count = parse_projects(argv)
    if count is None:
        print(USAGE, file=sys.stderr)
        return 2
    projects = prepare_projects(count)
    seconds = measured_seconds(mock_result_files())
    groups = split_into_groups(list_test_files(), seconds, count)
    for project, group in zip(projects, groups):
        print(f"[{project.name}] 組: 見込み {group_seconds(group, seconds) / 60:.1f} 分: {' '.join(group)}", flush=True)
    remove_previous_mock_results()
    os.makedirs(os.path.join(ROOT, RUNS_DIR), exist_ok=True)
    for project in projects:
        code = subprocess.call(project.compose("build"), cwd=ROOT)
        if code != 0:
            print(f"[{project.name}] イメージを作れませんでした（終了コード {code}）", file=sys.stderr)
            return 1
    exit_codes: dict[int, int] = {}
    threads = [
        threading.Thread(target=run_group, args=(project, group, exit_codes))
        for project, group in zip(projects, groups)
        if group
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    for project in projects:
        subprocess.call(project.compose("down"), cwd=ROOT)
    passed = len(exit_codes) == len(threads) and all(code == 0 for code in exit_codes.values())
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
