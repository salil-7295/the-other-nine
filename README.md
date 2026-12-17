# The other nine (work in progress)

When a team loses the ball, the presser gets the credit or the blame. This project measures the
rest of the team: how far each defender is from his own settled slot in the seconds after a loss,
how fast the shape reforms, and which defender's zone the opponent played into.

Data: SkillCorner Open Data, A-League 2024/25 (20 matches). Draft README; the final one is
written for the Analytics Cup 2.0 submission.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
scripts/get_data.sh
othernine            # writes outputs/losses.csv and outputs/curves.npy
```
