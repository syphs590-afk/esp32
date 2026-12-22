# GitHub upload and team workflow

## One shared repository

Use a single repository owned by a team member. Each teammate should work
under their own GitHub account and make real changes that they have tested
and can explain. The initial LLM-assisted source is a starting point for the
team; merely splitting unchanged files across accounts does not establish
meaningful contributions.

1. Sign in at https://github.com/new and create a repository, e.g.
   `CSEN-B403-Team25-ESP-Controller`. Follow TA visibility requirements;
   if private, give the TA access. Initialize the repository with a README
   so the main branch exists.
2. In the repository, choose Settings > Collaborators > Add people. Invite
   the other two team members through their usernames. Each must accept
   the invitation.
3. Extract the ZIP. Open the `esp-room-controller` directory. This is the
   shared source tree. Never upload the sibling `PRIVATE-DEVICE-SETUP`
   directory, the real allowlist.txt or a real Wi-Fi password.
4. Assign genuine work and review the specific source files below.

| Member | Technical ownership and meaningful tasks | Files |
|---|---|---|
| 1: networking and access | Confirm AP WPA2/DHCP, station-table format, denied/authorized cases and partial connection recovery. Fix or improve implementation and document actual findings. | firmware/main.py, firmware/server.py, firmware/access.py, firmware/settings.py, firmware/allowlist.example.txt |
| 2: hardware and protocol | Confirm board LED polarity, tune touch thresholds with actual readings, verify all APIs and write/extend tests reflecting observations. | firmware/controller.py, firmware/protocol.py, tests/ |
| 3: dashboard and evaluation | Review and improve mobile control/synchronization UI, measure latency/touch delay and record actual results with comparisons. | firmware/dashboard.html, README.md, docs/ |

5. One member imports the reviewed initial project as a baseline using
   **Add file > Upload files**. Drag the source directory's contents
   (not the ZIP and not its parent) to the browser. Confirm
   firmware/, tests/, docs/ and README.md appear at the root and commit.
6. Each student signs into their own account, makes changes in their
   owned files and commits them to the shared repository. For a single
   text file, open it in GitHub and click the pencil to edit it; for
   multiple files, use Add file > Upload files from the correct repository
   directory. Use clear commit messages describing what actually changed
   and was tested. If a new branch is required, create a pull request and
   merge it before submitting.
7. Refresh the repository and review the commit history and contributors
   with the other two students. Test the final combined source locally and
   on the ESP32. Submit the repository URL, not a zipped file inside it.

## Optional command-line route

Each student should clone on their own computer and authenticate as themselves
in GitHub Desktop or Git Credential Manager. Replace the repository URL below
with your actual link.

```sh
git clone https://github.com/OWNER/CSEN-B403-Team25-ESP-Controller.git
cd CSEN-B403-Team25-ESP-Controller
git pull
# Copy your revised project files into their matching repository folders.
git status
git add firmware/controller.py firmware/protocol.py tests/test_project.py
git commit -m "Describe your real controller/API change and test"
git push origin main
```

The example git add list is for member 2; use your own task's changed files.
Set Git identity to the contributor's actual GitHub-linked email if missing.
For a protected branch use a feature branch and a pull request instead.

Before pushing, inspect `git status` and `git diff --cached`. Never publish
private device addresses or an actual Wi-Fi password. Never use another
student's account or fabricate contributions, test results or commit history.
