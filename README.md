# job-opportunity-agent
Creating an IA agent to review job opportunity emails from Gmail account

## Structure

```
job-opportunity-agent/
├── src/main.py        # entry point
├── src/services/      # job selection for deep analysis
├── src/reporting/     # CSV-backed job history
├── data/jobs.csv      # job opportunities
├── reports/           # generated reports
├── requirements.txt
└── README.md
```

`jobs.csv` is the source of truth. Reappearing jobs update `last_seen` and their
score without replacing existing deep-analysis results. Deep analysis is not
run yet.

Running the main flow also generates `reports/review.html` and opens it in the
default browser. The standalone page groups all saved opportunities into AUTO
(80+), REVIEW (50-79), and REJECTED (<50), supports title/company search, saves
AUTO and REVIEW selections in browser local storage, and exports selected jobs
as `selected-jobs.json`.

## Usage

```
pip install -r requirements.txt
python src/main.py
```
