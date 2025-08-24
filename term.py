import os
import re
import requests
import tkinter as tk
from tkinter import filedialog
import subprocess
import platform
from concurrent.futures import ThreadPoolExecutor, as_completed
from tqdm import tqdm

# Function to sanitize folder name
def sanitize_filename(name):
    return re.sub(r'[\\/*?:"<>|]', "_", name)

# Open file dialog to choose destination directory
def choose_directory():
    root = tk.Tk()
    root.withdraw()  # Hide the main window
    return filedialog.askdirectory(title="Choose destination folder")

def open_file_explorer(path):
    if platform.system() == "Windows":
        subprocess.Popen(f'explorer "{path}"')
    elif platform.system() == "Darwin":  # macOS
        subprocess.Popen(["open", path])
    else:  # Linux and others
        subprocess.Popen(["xdg-open", path])

def download_page(issue_number, page_num, issue_dir, headers):
    """Download a single page and save it."""
    url = f'https://d2pqb2rl3mcws3.cloudfront.net/Periodicals/{issue_number}/files/page/{page_num}.png'
    try:
        response = requests.get(url, headers=headers, timeout=15)
        if response.status_code == 200:
            with open(os.path.join(issue_dir, f"{page_num}.png"), 'wb') as f:
                f.write(response.content)
            return True, page_num
        else:
            return False, f"HTTP {response.status_code} on page {page_num}"
    except Exception as e:
        return False, f"Error on page {page_num}: {e}"

def main():
    base_dir = choose_directory()
    if not base_dir:
        print("No directory selected. Exiting.")
        return

    issue_number = input("Enter the issue number (e.g., 116330_194408_002_012): ").strip()
    sanitized_issue = sanitize_filename(issue_number)

    issue_dir = os.path.join(base_dir, sanitized_issue)
    os.makedirs(issue_dir, exist_ok=True)

    try:
        num_pages = int(input("Enter the number of pages: "))
    except ValueError:
        print("Invalid number of pages. Exiting.")
        return

    headers = {
        'sec-ch-ua-platform': '"Windows"',
        'Referer': f'https://d2pqb2rl3mcws3.cloudfront.net/Periodicals/{issue_number}/index.html',
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/139.0.0.0 Safari/537.36',
        'sec-ch-ua': '"Not;A=Brand";v="99", "Google Chrome";v="139", "Chromium";v="139"',
        'DNT': '1',
        'sec-ch-ua-mobile': '?0'
    }

    max_workers = min(50, num_pages)  # Handle case when pages < workers
    print(f"Starting downloads with {max_workers} concurrent workers...")

    results = []
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {executor.submit(download_page, issue_number, i, issue_dir, headers): i for i in range(1, num_pages + 1)}

        for future in tqdm(as_completed(futures), total=len(futures), desc="Downloading pages", unit="page"):
            success, info = future.result()
            if not success:
                results.append(info)

    if results:
        print("\nSome downloads failed:")
        for r in results:
            print(f" - {r}")
    else:
        print("\nAll pages downloaded successfully.")

    # Open file explorer in the created directory
    open_file_explorer(issue_dir)

if __name__ == "__main__":
    main()
