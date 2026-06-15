import subprocess
import sys

if __name__ == "__main__":
    print("Installing requirements...")
    subprocess.run([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"], check=True)

    print("Installing Playwright browsers...")
    subprocess.run([sys.executable, "-m", "playwright", "install"], check=True)

    print("\n✅ Setup complete! Run 'python main.py' to start MARK XXXVII.")

