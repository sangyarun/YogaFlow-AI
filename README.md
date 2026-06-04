## YogaFlow AI

YogaFlow AI is a beginner-friendly Streamlit MVP that generates personalized
yoga routines from a synthetic pose dataset.

The app uses a deterministic architecture:

```text
User inputs
-> load CSV
-> filter unsafe poses
-> score matching poses
-> build warm-up/main/cool-down routine
-> display table + charts
```

Safety logic is driven by `yoga_poses.csv`. Selected physical restrictions are
treated as hard filters, so poses with matching contraindications are excluded
before scoring or routine generation.

## Features

- Six Streamlit tabs: Home, Build Routine, My Routine, Insights, Pose Library,
  and About the Data
- Routine generation based on available time, wellness goal, experience level,
  and physical restrictions
- Deterministic safety filtering from CSV fields
- Warm-up, main practice, and cool-down sequencing
- Interactive Plotly charts for time allocation, intensity, timeline, and body
  focus
- Searchable pose library
- Clear safety disclaimer

## Data

`yoga_poses.csv` is a synthetic dataset for the MVP. It includes pose names,
routine section, experience level, intensity, wellness goals, body focus areas,
contraindications, modifications, props, duration, breath cues, and descriptions.

This dataset is for demonstration and general wellness use only. It is not a
substitute for medical care, physical therapy, or personalized instruction from
a qualified yoga teacher.

## Run the App

From the project root:

```bash
uv run streamlit run app.py
```

If dependencies are not installed yet, `uv` will use the project configuration
to prepare the environment.
