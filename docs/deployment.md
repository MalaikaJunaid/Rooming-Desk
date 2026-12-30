# Deployment and synchronization

## Public demo

[Rooming Desk on GitHub Pages](https://malaikajunaid.github.io/Rooming-Desk/) is a static walkthrough. GitHub Pages publishes the docs folder on main. Keep this whole directory public-safe. The local build calls the Python engine on fixed replay records and an isolated fictional model example. It refreshes docs/fixtures.js and docs/illustration.js and writes the five-file preview to the ignored `_site/` directory. No database, environment file, password, provider connection or user upload is involved.

To preview locally, run the following from the repository root after installing dependencies.

```powershell
.\.venv\Scripts\python.exe -m scripts.build_pages
.\.venv\Scripts\python.exe -m http.server 8080 --bind 127.0.0.1 --directory _site
```

Open [the local preview](http://127.0.0.1:8080). Request a correction, switch versions, inspect the withheld model case and reset. For automated checks see [QA](STATUS.md#run-checks-locally).

## Publish changes

1. Pull main with `git pull --ff-only` from a clean working tree. Keep research inputs, real events and credentials outside the repository.
2. Run unit tests, Ruff and browser checks. Run `python -m scripts.build_pages` after changing the engine, fixtures or artwork. Commit the regenerated files along with any HTML, CSS and JavaScript changes. Inspect `git status --short`, stage only reviewed files, then check `git diff --cached --stat` and the actual diff. Ignore patterns cannot protect previously tracked files.
3. Commit and use `git push origin main`. In repository Settings → Pages choose **Deploy from a branch** and select **main** and **/docs**. Monitor [Actions](https://github.com/MalaikaJunaid/Rooming-Desk/actions) and check the project URL in a signed-out browser. Application checks run locally. The [CI template](../automation/ci.yml.example) and [alternative Pages workflow](../automation/pages.yml.example) are inactive. To enable CI with workflow-authorized credentials, copy the CI template to `.github/workflows/ci.yml`. Only enable the alternative Pages workflow if also switching the publishing source to GitHub Actions.
4. If a deployment fails, inspect its job log. Revert the faulty commit and push the revert. Keep operational files out of issues and logs.

## Private application

Follow the [Windows setup](../README.md#start-on-windows) and [account guide](team.md). Bare Streamlit and the Dockerfile default to locked demo mode. To run that mode locally, build with `docker build -t rooming-desk .` and run `docker run --rm -p 127.0.0.1:8501:8501 rooming-desk`. No secret belongs in an image. The private app needs a Python process and durable protected storage. Keep it on loopback until access, retention, transport, backups and tenant requirements have been reviewed for the intended environment.
