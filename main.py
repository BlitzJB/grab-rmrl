import os
import re
import requests
import tempfile
import zipfile
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
import streamlit as st

# Function to sanitize folder name
def sanitize_filename(name):
    return re.sub(r'[\\/*?:"<>|]', "_", name)

def extract_issue_id(book_url: str) -> str:
    """Extract issue id from the given book URL."""
    match = re.search(r"id=([\w_]+)", book_url)
    if match:
        return match.group(1)
    else:
        raise ValueError("Could not extract issue id from URL.")

def fetch_page_count(issue_id: str, headers: dict) -> int:
    """Fetch config.js and extract totalPageCount."""
    config_url = f"https://d2pqb2rl3mcws3.cloudfront.net/Periodicals/{issue_id}/javascript/config.js"
    resp = requests.get(config_url, headers=headers, timeout=15)
    resp.raise_for_status()
    match = re.search(r'"totalPageCount"\s*:\s*(\d+)', resp.text)
    if match:
        return int(match.group(1))
    else:
        raise ValueError("Could not find totalPageCount in config.js")

def download_page(issue_id, page_num, issue_dir, headers, retries=3, delay=2):
    """Download a single page with retry logic."""
    url = f'https://d2pqb2rl3mcws3.cloudfront.net/Periodicals/{issue_id}/files/page/{page_num}.png'
    attempt = 0
    while attempt < retries:
        try:
            response = requests.get(url, headers=headers, timeout=15)
            if response.status_code == 200:
                with open(os.path.join(issue_dir, f"{page_num}.png"), 'wb') as f:
                    f.write(response.content)
                return True, page_num
            else:
                error_msg = f"HTTP {response.status_code}"
        except Exception as e:
            error_msg = str(e)

        attempt += 1
        if attempt < retries:
            time.sleep(delay)  # backoff before retrying
        else:
            return False, f"Page {page_num} failed after {retries} attempts ({error_msg})"

def create_zip(source_dir, zip_path):
    """Zip up all files in source_dir into zip_path."""
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
        for root, _, files in os.walk(source_dir):
            for file in files:
                abs_path = os.path.join(root, file)
                rel_path = os.path.relpath(abs_path, source_dir)
                zipf.write(abs_path, rel_path)
    return zip_path

def main():
    st.title("📚 Periodical Downloader")

    book_url = st.text_input("Enter the book URL", placeholder="e.g., https://rmrl.in/en/dl/periodicals/periodical/issue?id=116330_194411_003_003")

    if st.button("Start Download"):
        if not book_url.strip():
            st.error("Please enter a valid book URL.")
            return

        try:
            issue_id = extract_issue_id(book_url)
        except ValueError as e:
            st.error(str(e))
            return

        sanitized_issue = sanitize_filename(issue_id)

        # Temporary directory for this session
        tmp_dir = tempfile.mkdtemp()
        issue_dir = os.path.join(tmp_dir, sanitized_issue)
        os.makedirs(issue_dir, exist_ok=True)

        headers = {
            'sec-ch-ua-platform': '"Windows"',
            'Referer': f'https://d2pqb2rl3mcws3.cloudfront.net/Periodicals/{issue_id}/index.html',
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/139.0.0.0 Safari/537.36',
            'sec-ch-ua': '"Not;A=Brand";v="99", "Google Chrome";v="139", "Chromium";v="139"',
            'DNT': '1',
            'sec-ch-ua-mobile': '?0'
        }

        try:
            num_pages = fetch_page_count(issue_id, headers)
        except Exception as e:
            st.error(f"Failed to fetch page count: {e}")
            return

        max_workers = min(50, num_pages)
        st.info(f"Downloading {num_pages} pages with {max_workers} concurrent workers...")

        progress = st.progress(0)
        status = st.empty()

        results = []
        completed = 0

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = {
                executor.submit(download_page, issue_id, i, issue_dir, headers): i
                for i in range(1, num_pages + 1)
            }

            for future in as_completed(futures):
                success, info = future.result()
                completed += 1
                progress.progress(completed / num_pages)
                if not success:
                    results.append(info)
                status.text(f"Downloaded {completed}/{num_pages} pages")

        if results:
            st.warning("Some downloads failed:")
            for r in results:
                st.text(f"- {r}")
        else:
            st.success("All pages downloaded successfully!")

        # Create zip file
        zip_path = os.path.join(tmp_dir, f"{sanitized_issue}.zip")
        create_zip(issue_dir, zip_path)

        # Provide download button
        with open(zip_path, "rb") as f:
            st.download_button(
                label="📥 Download All as ZIP",
                data=f,
                file_name=f"{sanitized_issue}.zip",
                mime="application/zip"
            )

if __name__ == "__main__":
    main()
