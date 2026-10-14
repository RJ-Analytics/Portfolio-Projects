# Publishing this project on GitHub

## 1. Check locally

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python run_all.py                                       # ~40 s; regenerates everything
python tests/validate_sql_on_sqlite.py                  # expect: 23/23 checks passed
```

## 2. Personalise before you push

- [ ] README: replace `TABLEAU_PUBLIC_URL`, your GitHub / LinkedIn / email in the "About" block.
- [ ] LICENSE: confirm the name and year.
- [ ] Open `reports/figures/` and make sure every chart renders and reads clearly.
- [ ] Skim every doc once - if you cannot explain a sentence, rewrite or delete it.
- [ ] Do **not** add personal details such as phone numbers, registration numbers or student IDs to any file.

## 3. Create the repository and push

On github.com click **New repository**:
- Name: `retail-coop-member-retention`
- Description: *Retail co-op member retention: data cleaning, SQL, RFM, cohorts, churn model and Tableau dashboard (simulated Uganda data)*
- Public, **no** README / .gitignore / licence (the repo already has them)

Then in the project folder:

```bash
git init
git add .
git commit -m "Initial commit: retail co-op retention case study"
git branch -M main
git remote add origin https://github.com/<your-username>/retail-coop-member-retention.git
git push -u origin main
```

Sizes: raw data is about 29 MB and the largest file is 17.7 MB, well under GitHub's 100 MB per-file limit, so Git LFS is not needed.
`data/processed/` and `data/sql_ready/` are git-ignored because `run_all.py` recreates them.

## 4. Polish the repo page

1. **About box** (gear icon): add the description, the Tableau Public link as the website, and topics:
   `data-analysis`, `customer-retention`, `churn-prediction`, `rfm-analysis`, `cohort-analysis`, `sql`, `mysql`, `python`, `pandas`, `scikit-learn`, `tableau`, `uganda`.
2. **Pin** the repository on your GitHub profile.
3. Add the Tableau screenshot to `tableau/dashboard_preview.png` and uncomment the image in the README.
4. Create a **Release** (v1.0) so there is a clean snapshot to link from your CV.
5. In your profile README or CV, link to the repo with a one-line result, for example:
   *"Segmented 12,400 co-op members and built a churn model (AUC 0.72) showing tenure alone is no better than random for targeting retention spend."*

## 5. Commit habits recruiters notice

- Small commits with clear messages (`Add cohort heatmap`, `Fix 10x basket correction`).
- Never commit secrets or personal data.
- Keep the README accurate: if you change a number in code, rerun `run_all.py` and update the README.

## 6. If someone asks you about it

Be ready to explain, in plain words: the churn definition and why; how you avoided leakage (time-based split); what AUC 0.72 does and does not mean; what the data cannot tell you (whether a retention offer *works*, because there is no treatment/control data).
