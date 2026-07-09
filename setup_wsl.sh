#!/bin/bash
# ============================================
#  WSL Ubuntu 环境一键安装脚本
#  Git + Node.js 22 LTS + Python 3.11
# ============================================
set -e

echo "=========================================="
echo "  开始安装开发环境"
echo "=========================================="

# ---------- 1. Git ----------
echo ""
echo "[1/3] 安装 Git..."
sudo apt update -y
sudo apt install -y git
echo "Git 版本:"
git --version

# ---------- 2. Node.js 22 LTS ----------
echo ""
echo "[2/3] 安装 Node.js 22 LTS..."
curl -fsSL https://deb.nodesource.com/setup_22.x | sudo -E bash -
sudo apt install -y nodejs
echo "Node.js 版本:"
node --version
echo "npm 版本:"
npm --version

# 配置淘宝镜像
npm config set registry https://registry.npmmirror.com
echo "npm 镜像已设置为淘宝源"

# ---------- 3. Python 3.11 ----------
echo ""
echo "[3/3] 安装 Python 3.11..."
sudo apt install -y python3.11 python3.11-venv python3-pip
echo "Python 版本:"
python3.11 --version
echo "pip 版本:"
pip3 --version

# 配置 pip 清华镜像
pip3 config set global.index-url https://pypi.tuna.tsinghua.edu.cn/simple
echo "pip 镜像已设置为清华源"

echo ""
echo "=========================================="
echo "  安装完成！"
echo "=========================================="
echo ""
echo "手动配置 Git 用户信息（请替换为你的信息）："
echo "  git config --global user.name \"你的用户名\""
echo "  git config --global user.email \"your-email@example.com\""
echo ""
