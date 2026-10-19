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
score without replacing existing deep-analysis results. Jobs scoring at least
80 that have not been analyzed are selected (up to 25) and printed by the main
flow; deep analysis is not run yet.

## Usage

```
pip install -r requirements.txt
python src/main.py
```
