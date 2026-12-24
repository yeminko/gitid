#!/usr/bin/env python3

from typing import Literal
import time
import subprocess
import threading
import os
import sys
import argparse
from argparse import ArgumentParser
from pathlib import Path

__version__ = "v1.0.2"


def spinner(stop_event) -> None:
    frames = ["⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏"]
    index = 0
    start_time = time.time()

    while not stop_event.is_set():
        elapsed = time.time() - start_time
        frame = frames[index]

        print(f"\r{frame} Searching... {elapsed:.1f}s", end="", flush=True)
        index += 1

        if index >= len(frames):
            index = 0

        time.sleep(0.1)


def search_git_repositories(search_path) -> list[Path]:
    start_time = time.time()
    repo_paths: list[Path] = []
    stop_event = threading.Event()

    spinner_thread = threading.Thread(
        target=spinner, args=(stop_event,), daemon=True)
    spinner_thread.start()

    try:
        IGNORED: set[str] = {"node_modules", "venv", ".venv", "env",
                             "__pycache__", ".Trash", "Library", ".cache"}

        for root, dirs, files in os.walk(search_path):
            dirs[:] = [d for d in dirs if d not in IGNORED]
            if ".git" in dirs:
                repo_paths.append(Path(root))
                # Remove the ".git" directory from the list to prevent descending into it
                dirs.remove(".git")
    finally:
        stop_event.set()
        spinner_thread.join(timeout=0.5)
        # Clean up the spinner line output
        print("\r" + " " * 40 + "\r", end="", flush=True)
        elapsed = time.time() - start_time
        print(f"Found {len(repo_paths)} repositories in {elapsed:.1f}s")

    return sorted(repo_paths)


def get_git_info(repo_path: Path, config_key: str) -> str:
    command = ["git", "-C", str(repo_path), "config", "--local", config_key]
    result = subprocess.run(command, capture_output=True, text=True)

    value = result.stdout.strip() if result.returncode == 0 else "(not set)"
    return value


def get_git_username(repo_path: Path) -> str:
    return get_git_info(repo_path, "user.name")


def get_git_email(repo_path: Path) -> str:
    return get_git_info(repo_path, "user.email")


def display_git_repositories(repo_paths: list[Path]) -> None:
    print(f"\n{'#':<4} {'Path':<60} {'Username':<25} {'Email'}")
    print("-" * 120)

    for index, repo_path in enumerate(repo_paths, start=1):
        username = get_git_username(repo_path)
        email = get_git_email(repo_path)

        path_str = str(repo_path)
        if len(path_str) > 58:
            path_str = "..." + path_str[-55:]
        print(f"{index:<4} {path_str:<60} {username:<25} {email}")


def update_git_info(repo_path: Path, config_key: str, value: str) -> None:
    command = ["git", "-C", str(repo_path), "config",
               "--local", config_key, value]
    subprocess.run(command, capture_output=True, text=True)


def update_git_username(repo_path: Path, username: str) -> None:
    update_git_info(repo_path, "user.name", username)


def update_git_email(repo_path: Path, email: str) -> None:
    update_git_info(repo_path, "user.email", email)


def update_git_repository(repo_path: Path, username: str | None, email: str | None) -> None:
    if username:
        update_git_username(repo_path, username)
    if email:
        update_git_email(repo_path, email)


def update_git_repositories(repo_paths: list[Path], username: str | None, email: str | None) -> None:
    for repo_path in repo_paths:
        update_git_repository(repo_path, username, email)


def create_parser() -> ArgumentParser:
    parser = argparse.ArgumentParser(description="Git Identity Manager")

    parser.add_argument("path",
                        type=str,
                        nargs="?",
                        default=str(Path.home()),
                        help="Specify a path to search for Git repositories (default: home directory)")

    parser.add_argument("-v", "--version",
                        action="version",
                        version=f"Git Identity Manager {__version__}",
                        help="Show the version of Git Identity Manager")

    return parser


def prompt_options() -> Literal["ALL", "SPECIFIC"]:
    print("\nUpdate Git user config:")
    print("  [1] All repos")
    print("  [2] One repo")
    print("  [q] Quit")

    choice = input("\nChoice [1, 2, q]: ").strip().lower()

    if choice == "1":
        return "ALL"
    elif choice == "2":
        return "SPECIFIC"
    elif choice == "q":
        sys.exit(0)
    else:
        print("Invalid choice.")
        sys.exit(1)


def prompt_username() -> str:
    username = input("Enter new username: ").strip()
    if not username:
        print("Username cannot be empty.")
        sys.exit(1)
    return username


def prompt_email() -> str:
    email = input("Enter new email: ").strip()
    if not email:
        print("Email cannot be empty.")
        sys.exit(1)
    return email


def prompt_repo_index(repo_paths: list[Path]) -> int:
    try:
        repo_number = int(
            input(f"Repo number [1-{len(repo_paths)}]: ").strip())

        if repo_number < 1 or repo_number > len(repo_paths):
            print("Invalid repository number.")
            sys.exit(1)

        index = repo_number - 1
        return index
    except ValueError:
        print("Invalid input. Please enter a number.")
        sys.exit(1)


def prompt_update_options(repo_scope: Literal["ALL", "SPECIFIC"]) -> Literal["USERNAME", "EMAIL", "BOTH"]:

    if repo_scope == "ALL":
        header = "Update for all repos: "
    else:
        header = "Update for one repo: "

    print(f"\n{header}")
    print("  [1] Username")
    print("  [2] Email")
    print("  [3] Both")

    choice = input("\nEnter your choice: ").strip()

    if choice == "1":
        return "USERNAME"
    elif choice == "2":
        return "EMAIL"
    elif choice == "3":
        return "BOTH"
    else:
        print("Invalid choice.")
        sys.exit(1)


def prompt_update_values(repo_scope: Literal["ALL", "SPECIFIC"]) -> tuple[str | None, str | None]:
    choice = prompt_update_options(repo_scope)

    if choice == "USERNAME":
        username = prompt_username()
        return username, None
    elif choice == "EMAIL":
        email = prompt_email()
        return None, email
    elif choice == "BOTH":
        username = prompt_username()
        email = prompt_email()
        return username, email
    else:
        print("Invalid choice.")
        sys.exit(1)


def prompt_for_specific_values(repo_scope: Literal["ALL", "SPECIFIC"]) -> tuple[str | None, str | None]:
    choice = prompt_update_options(repo_scope)

    if choice == "USERNAME":
        username = prompt_username()
        return username, None
    elif choice == "EMAIL":
        email = prompt_email()
        return None, email
    elif choice == "BOTH":
        username = prompt_username()
        email = prompt_email()
        return username, email
    else:
        print("Invalid choice.")
        sys.exit(1)


def update_all_interactive(repo_paths: list[Path]) -> None:
    username, email = prompt_update_values("ALL")
    update_git_repositories(repo_paths, username, email)
    print(f"\nUpdated {len(repo_paths)} repositories.")


def update_specific_interactive(repo_path: Path) -> None:
    repo_name = repo_path.name
    print(
        f"\nUpdating \033[92m{repo_name}\033[0m (press Enter to keep current):")
    username, email = prompt_update_values("SPECIFIC")
    update_git_repository(repo_path, username, email)
    print(f"\nUpdated repository: {repo_path}")


def main():
    parser = create_parser()
    args = parser.parse_args()
    args_path = args.path

    print(f"Searching in: {args_path}")
    repo_paths = search_git_repositories(args_path)

    if not repo_paths:
        print("No repositories found.")
        return

    display_git_repositories(repo_paths)

    choice = prompt_options()

    if choice == "ALL":
        update_all_interactive(repo_paths)
        display_git_repositories(repo_paths)
    elif choice == "SPECIFIC":
        index = prompt_repo_index(repo_paths)
        repo_path = repo_paths[index]
        update_specific_interactive(repo_path)
        display_git_repositories([repo_path])


if __name__ == "__main__":
    main()
