# =============================================================================
# Downloading the newest RKI data
# -----------------------------------------------------------------------------
# What this script does:
#   Downloads the newest version of every raw file the project reads from the
#   RKI open-data repositories on GitHub, and writes data/raw/versions.csv with
#   the repository commit of each file. versions.csv only changes when RKI has
#   published new data, which is how the weekly update notices new data.
#
# Agenda:
#   1. Settings
#   2. Asking GitHub for the newest version of a file
#   3. Downloading one file
#   4. Running the download
#
# How to run (from the Code folder):
#   Click the run button in VS Code, or type: python3 data/download_data.py
# =============================================================================


# -----------------------------------------------------------------------------
# 1. Settings
# -----------------------------------------------------------------------------

# Import csv to write the version file.
import csv
# Import json to read GitHub's answers.
import json
# Import os to read an optional access token from the environment.
import os
# Import urllib to download files without an extra library.
import urllib.request
# Import Path to find the Code folder and to create folders.
from pathlib import Path

# Find the Code folder, one level above data/.
CODE_FOLDER = Path(__file__).resolve().parent.parent
# Set the file in which the version of every raw file is recorded.
VERSIONS_FILE = CODE_FOLDER / "data" / "raw" / "versions.csv"
# Store, for every raw file, the RKI repository and the file name inside it (RKI open data on GitHub).
RAW_FILE_SOURCES = {}
# The national wastewater curve comes from the AMELAG repository.
RAW_FILE_SOURCES["data/raw/amelag/amelag_aggregierte_kurve.tsv"] = ("robert-koch-institut/Abwassersurveillance_AMELAG", "amelag_aggregierte_kurve.tsv")
# The influenza cases come from the influenza repository.
RAW_FILE_SOURCES["data/raw/rki_cases/IfSG_Influenzafaelle.tsv"] = ("robert-koch-institut/Influenzafaelle_in_Deutschland", "IfSG_Influenzafaelle.tsv")
# The RSV cases come from the RSV repository.
RAW_FILE_SOURCES["data/raw/rki_cases/IfSG_RSVfaelle.tsv"] = ("robert-koch-institut/Respiratorische_Synzytialvirusfaelle_in_Deutschland", "IfSG_RSVfaelle.tsv")
# The COVID-19 cases come from the COVID-19 repository.
RAW_FILE_SOURCES["data/raw/rki_cases/IfSG_COVID-19-Faelle.tsv"] = ("robert-koch-institut/COVID-19-Faelle_in_Deutschland", "IfSG_COVID-19-Faelle.tsv")


# -----------------------------------------------------------------------------
# 2. Asking GitHub for the newest version of a file
# -----------------------------------------------------------------------------

# Define a function that fetches a web address and returns its content as bytes.
def fetch(url):
    """Take a web address; return the downloaded content as bytes."""
    # Prepare the request with a plain client name.
    request = urllib.request.Request(url, headers={"User-Agent": "outbreak-monitor"})
    # Read the access token that GitHub Actions provides, if there is one; it raises GitHub's request limit.
    token = os.environ.get("GITHUB_TOKEN")
    # Send the token only to GitHub's interface, never to other addresses.
    if token and url.startswith("https://api.github.com/"):
        # Add the token to the request.
        request.add_header("Authorization", f"Bearer {token}")
    # Open the address, waiting at most 60 seconds.
    with urllib.request.urlopen(request, timeout=60) as response:
        # Return the content.
        return response.read()


# Define a function that asks GitHub for the newest commit that changed a file.
def newest_commit(repository, file_in_repository):
    """Take a repository such as "robert-koch-institut/Influenzafaelle_in_Deutschland" and a file name; return the commit id and its date."""
    # Build the address of GitHub's list of commits that touched this file, newest first.
    url = f"https://api.github.com/repos/{repository}/commits?path={file_in_repository}&per_page=1"
    # Read the answer as a list of commits.
    commits = json.loads(fetch(url))
    # Take the newest commit.
    commit = commits[0]
    # Return its id and the day it was made.
    return commit["sha"], commit["commit"]["committer"]["date"][:10]


# -----------------------------------------------------------------------------
# 3. Downloading one file
# -----------------------------------------------------------------------------

# Define a function that downloads one file exactly as it was in a given commit.
def download_file(repository, file_in_repository, commit, local_path):
    """Take a repository, a file name, a commit id and a local path; save the file there."""
    # Build the address of the raw file in that commit.
    url = f"https://raw.githubusercontent.com/{repository}/{commit}/{file_in_repository}"
    # Download the file.
    content = fetch(url)
    # Create the folder of the local file if it does not exist yet.
    Path(local_path).parent.mkdir(parents=True, exist_ok=True)
    # Write the file unchanged.
    Path(local_path).write_bytes(content)


# -----------------------------------------------------------------------------
# 4. Running the download
# -----------------------------------------------------------------------------

# Run the download only when this file is started directly.
if __name__ == "__main__":
    # 4.1 Download every raw file in its newest version.
    # Start an empty list for the rows of the version file.
    version_rows = []
    # Go through the raw files listed in the settings.
    for local_path in RAW_FILE_SOURCES:
        # Read the repository and the file name inside it.
        repository, file_in_repository = RAW_FILE_SOURCES[local_path]
        # Ask GitHub for the newest commit of this file.
        commit, commit_date = newest_commit(repository, file_in_repository)
        # Download the file as it is in that commit.
        download_file(repository, file_in_repository, commit, CODE_FOLDER / local_path)
        # Store the version of this file.
        version_rows.append({"file": local_path, "repository": repository, "commit": commit, "commit_date": commit_date})
        # Print what was downloaded.
        print(f"{local_path}: commit {commit[:7]} from {commit_date}")

    # 4.2 Write the version file.
    # Open the version file for writing.
    with open(VERSIONS_FILE, "w", newline="") as version_file:
        # Prepare a writer with the column names.
        writer = csv.DictWriter(version_file, fieldnames=["file", "repository", "commit", "commit_date"])
        # Write the column names.
        writer.writeheader()
        # Write one row per file.
        writer.writerows(version_rows)
