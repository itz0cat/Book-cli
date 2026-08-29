#!/usr/bin/env bash
#
# Book-CLI Automated Installer
# Supports Termux (Android), Debian, Ubuntu, Arch, Fedora, and macOS
#

set -e

GREEN="\033[0;32m"
BLUE="\033[0;34m"
YELLOW="\033[1;33m"
RESET="\033[0m"

echo -e "${BLUE}=====================================================${RESET}"
echo -e "${GREEN}       📚 Installing Book-CLI (OSINT Search Tool)     ${RESET}"
echo -e "${BLUE}=====================================================${RESET}"

# Check Python 3 installation
if ! command -v python3 &> /dev/null; then
    echo -e "${YELLOW}[!] Python 3 not found. Installing...${RESET}"
    if [ -n "$TERMUX_VERSION" ]; then
        pkg update && pkg install -y python git
    elif command -v apt-get &> /dev/null; then
        sudo apt-get update && sudo apt-get install -y python3 python3-pip python3-rich
    elif command -v pacman &> /dev/null; then
        sudo pacman -Sy --noconfirm python python-pip python-rich
    elif command -v dnf &> /dev/null; then
        sudo dnf install -y python3 python3-pip python3-rich
    fi
fi

INSTALL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo -e "${BLUE}[+] Installing dependencies...${RESET}"
python3 -m pip install -r "$INSTALL_DIR/requirements.txt" --break-system-packages 2>/dev/null || pip install -r "$INSTALL_DIR/requirements.txt" || true

chmod +x "$INSTALL_DIR/main.py"

# Symlink setup
if [ -d "/usr/local/bin" ] && [ -w "/usr/local/bin" ]; then
    ln -sf "$INSTALL_DIR/main.py" /usr/local/bin/book
    ln -sf "$INSTALL_DIR/main.py" /usr/local/bin/book-cli
    echo -e "${GREEN}[✔] Linked 'book' and 'book-cli' to /usr/local/bin/${RESET}"
elif [ -n "$PREFIX" ] && [ -d "$PREFIX/bin" ]; then
    ln -sf "$INSTALL_DIR/main.py" "$PREFIX/bin/book"
    ln -sf "$INSTALL_DIR/main.py" "$PREFIX/bin/book-cli"
    echo -e "${GREEN}[✔] Linked 'book' to Termux bin!${RESET}"
else
    mkdir -p "$HOME/.local/bin"
    ln -sf "$INSTALL_DIR/main.py" "$HOME/.local/bin/book"
    ln -sf "$INSTALL_DIR/main.py" "$HOME/.local/bin/book-cli"
    echo -e "${GREEN}[✔] Linked to ~/.local/bin/book (Ensure ~/.local/bin is in your PATH)${RESET}"
fi

echo -e "\n${GREEN}[✔] Book-CLI installed successfully!${RESET}"
echo -e "${BLUE}Run ${YELLOW}'book'${BLUE} to launch the interactive search control panel.${RESET}\n"
