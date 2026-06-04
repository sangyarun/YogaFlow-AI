from pathlib import Path
from typing import Dict, List

import pandas as pd
import plotly.express as px
import streamlit as st


DATA_PATH = Path("yoga_poses.csv")

LEVEL_RANK = {
    "Beginner": 1,
    "Intermediate": 2,
    "Advanced": 3,
}

SECTION_ORDER = ["Warm-up", "Main", "Cool-down"]


st.set_page_config(
    page_title="YogaFlow AI",
    layout="wide",
)


@st.cache_data
def load_pose_data() -> pd.DataFrame:
    """Load the pose library and normalize list-like fields for filtering."""
    poses = pd.read_csv(DATA_PATH)

    list_columns = [
        "wellness_goals",
        "body_focus",
        "contraindications",
        "props",
    ]
    for column in list_columns:
        poses[column] = poses[column].fillna("").astype(str)

    poses["level_rank"] = poses["experience_level"].map(LEVEL_RANK)
    return poses


def split_tags(value: str) -> List[str]:
    """Convert pipe-separated CSV fields into clean lowercase tags."""
    if not value:
        return []
    return [
        tag.strip().lower()
        for tag in value.split("|")
        if tag.strip() and tag.strip().lower() != "none"
    ]


def has_any_tag(value: str, selected_tags: List[str]) -> bool:
    """Return True when a CSV tag field contains at least one selected tag."""
    tags = set(split_tags(value))
    selected = {tag.lower() for tag in selected_tags}
    return bool(tags.intersection(selected))


def filter_unsafe_poses(
    poses: pd.DataFrame,
    selected_restrictions: List[str],
    experience_level: str,
) -> pd.DataFrame:
    """Apply deterministic safety filters based only on CSV fields."""
    allowed_level = LEVEL_RANK[experience_level]
    filtered = poses[poses["level_rank"] <= allowed_level].copy()

    if selected_restrictions:
        safe_mask = ~filtered["contraindications"].apply(
            lambda tags: has_any_tag(tags, selected_restrictions)
        )
        filtered = filtered[safe_mask].copy()

    return filtered


def score_poses(
    poses: pd.DataFrame,
    wellness_goal: str,
    experience_level: str,
) -> pd.DataFrame:
    """Score poses for goal fit, level fit, and sequence usefulness."""
    scored = poses.copy()
    selected_goal = wellness_goal.lower()

    scored["goal_match"] = scored["wellness_goals"].apply(
        lambda tags: selected_goal in split_tags(tags)
    )
    scored["level_match"] = scored["experience_level"].eq(experience_level)

    section_bonus = scored["section"].map(
        {
            "Warm-up": 2,
            "Main": 3,
            "Cool-down": 2,
        }
    )

    scored["score"] = (
        scored["goal_match"].astype(int) * 5
        + scored["level_match"].astype(int) * 2
        + section_bonus.fillna(0)
        + scored["duration_minutes"].clip(upper=4) * 0.2
    )
    return scored.sort_values(["section", "score", "english_name"], ascending=[True, False, True])


def section_time_budget(total_minutes: int) -> Dict[str, int]:
    """Split available time into warm-up, main practice, and cool-down."""
    warm_up = max(2, round(total_minutes * 0.2))
    cool_down = max(2, round(total_minutes * 0.2))
    main = max(1, total_minutes - warm_up - cool_down)

    if total_minutes <= 10:
        warm_up = 2
        cool_down = 2
        main = total_minutes - warm_up - cool_down

    return {
        "Warm-up": warm_up,
        "Main": main,
        "Cool-down": cool_down,
    }


def choose_section_poses(
    scored_poses: pd.DataFrame,
    section: str,
    target_minutes: int,
) -> pd.DataFrame:
    """Pick top-scoring poses until a section's time budget is filled."""
    section_poses = scored_poses[scored_poses["section"].eq(section)].copy()
    selected_rows = []
    used_minutes = 0.0

    for _, pose in section_poses.iterrows():
        duration = float(pose["duration_minutes"])
        if used_minutes + duration <= target_minutes + 0.5:
            selected_rows.append(pose)
            used_minutes += duration

        if used_minutes >= target_minutes:
            break

    return pd.DataFrame(selected_rows)


def build_routine(scored_poses: pd.DataFrame, total_minutes: int) -> pd.DataFrame:
    """Build a complete routine from warm-up, main, and cool-down sections."""
    budgets = section_time_budget(total_minutes)
    routine_parts = [
        choose_section_poses(scored_poses, section, budgets[section])
        for section in SECTION_ORDER
    ]

    routine = pd.concat(routine_parts, ignore_index=True)
    if routine.empty:
        return routine

    routine.insert(0, "step", range(1, len(routine) + 1))
    return routine


def routine_display_columns(routine: pd.DataFrame) -> pd.DataFrame:
    """Return a compact, user-friendly table for the generated routine."""
    columns = [
        "step",
        "section",
        "english_name",
        "sanskrit_name",
        "duration_minutes",
        "intensity",
        "body_focus",
        "breath_cue",
        "modification",
    ]
    return routine[columns].rename(
        columns={
            "step": "Step",
            "section": "Section",
            "english_name": "Pose",
            "sanskrit_name": "Sanskrit Name",
            "duration_minutes": "Minutes",
            "intensity": "Intensity",
            "body_focus": "Body Focus",
            "breath_cue": "Breath Cue",
            "modification": "Modification",
        }
    )


def show_safety_disclaimer() -> None:
    st.warning(
        "YogaFlow AI provides general wellness routines, not medical advice. "
        "Selected restrictions are treated as hard filters using the pose dataset. "
        "If you are pregnant, injured, managing chronic pain, recovering from surgery, "
        "or have a medical condition, consult a qualified professional before practicing."
    )


poses = load_pose_data()

st.title("YogaFlow AI")
st.caption("Personalized yoga routines from a deterministic, safety-filtered pose library.")

home_tab, build_tab, routine_tab, insights_tab, library_tab, data_tab = st.tabs(
    [
        "Home",
        "Build Routine",
        "My Routine",
        "Insights",
        "Pose Library",
        "About the Data",
    ]
)

with home_tab:
    st.header("Build a routine that fits your day")
    show_safety_disclaimer()

    col_a, col_b, col_c = st.columns(3)
    col_a.metric("Pose Library", f"{len(poses)} poses")
    col_b.metric("Wellness Goals", poses["wellness_goals"].str.split("|").explode().nunique())
    col_c.metric("Routine Sections", len(SECTION_ORDER))

    st.subheader("How it works")
    st.markdown(
        """
        1. Choose your available time, wellness goal, experience level, and restrictions.
        2. The app loads `yoga_poses.csv`.
        3. Poses with matching contraindications are removed.
        4. Remaining poses are scored for your goal and level.
        5. A warm-up, main practice, and cool-down routine is assembled.
        """
    )

with build_tab:
    st.header("Build Routine")

    available_goals = sorted(
        {
            tag.title()
            for tags in poses["wellness_goals"]
            for tag in split_tags(tags)
        }
    )
    available_restrictions = sorted(
        {
            tag.title()
            for tags in poses["contraindications"]
            for tag in split_tags(tags)
        }
    )

    with st.form("routine_builder"):
        col_a, col_b = st.columns(2)
        total_minutes = col_a.select_slider(
            "Available time",
            options=[10, 15, 20, 30, 45, 60],
            value=20,
            format_func=lambda minutes: f"{minutes} minutes",
        )
        wellness_goal = col_b.selectbox("Wellness goal", available_goals)

        col_c, col_d = st.columns(2)
        experience_level = col_c.selectbox(
            "Experience level",
            ["Beginner", "Intermediate", "Advanced"],
        )
        selected_restrictions = col_d.multiselect(
            "Physical limitations or restrictions",
            available_restrictions,
            help="These are hard filters. Poses tagged with selected restrictions are excluded.",
        )

        submitted = st.form_submit_button("Generate routine")

    if submitted:
        safe_poses = filter_unsafe_poses(
            poses,
            selected_restrictions,
            experience_level,
        )
        scored_poses = score_poses(safe_poses, wellness_goal, experience_level)
        routine = build_routine(scored_poses, total_minutes)

        st.session_state["routine"] = routine
        st.session_state["routine_inputs"] = {
            "available_time": total_minutes,
            "wellness_goal": wellness_goal,
            "experience_level": experience_level,
            "restrictions": selected_restrictions,
            "safe_pose_count": len(safe_poses),
        }

        if routine.empty:
            st.error(
                "No routine could be generated with these selections. "
                "Try fewer restrictions or a different experience level."
            )
        else:
            st.success("Routine generated. Open the My Routine tab to review it.")
            st.dataframe(routine_display_columns(routine), use_container_width=True)

with routine_tab:
    st.header("My Routine")
    show_safety_disclaimer()

    routine = st.session_state.get("routine")
    routine_inputs = st.session_state.get("routine_inputs")

    if routine is None or routine.empty:
        st.info("Build a routine first from the Build Routine tab.")
    else:
        col_a, col_b, col_c, col_d = st.columns(4)
        col_a.metric("Available Time", f"{routine_inputs['available_time']} min")
        col_b.metric("Generated Time", f"{routine['duration_minutes'].sum():.1f} min")
        col_c.metric("Goal", routine_inputs["wellness_goal"])
        col_d.metric("Safe Poses Considered", routine_inputs["safe_pose_count"])

        if routine_inputs["restrictions"]:
            st.caption(
                "Hard filters applied: "
                + ", ".join(routine_inputs["restrictions"])
            )
        else:
            st.caption("No physical restrictions selected.")

        st.dataframe(routine_display_columns(routine), use_container_width=True)

with insights_tab:
    st.header("Insights")
    routine = st.session_state.get("routine")

    if routine is None or routine.empty:
        st.info("Generate a routine to see charts.")
    else:
        col_a, col_b = st.columns(2)

        section_summary = (
            routine.groupby("section", as_index=False)["duration_minutes"]
            .sum()
            .sort_values("duration_minutes", ascending=False)
        )
        col_a.plotly_chart(
            px.pie(
                section_summary,
                names="section",
                values="duration_minutes",
                title="Time by Section",
                hole=0.35,
            ),
            use_container_width=True,
        )

        intensity_summary = (
            routine.groupby("intensity", as_index=False)
            .size()
            .rename(columns={"size": "poses"})
        )
        col_b.plotly_chart(
            px.bar(
                intensity_summary,
                x="intensity",
                y="poses",
                title="Intensity Mix",
                color="intensity",
            ),
            use_container_width=True,
        )

        timeline = routine[["step", "english_name", "duration_minutes", "intensity"]].copy()
        timeline["elapsed_minutes"] = timeline["duration_minutes"].cumsum()
        st.plotly_chart(
            px.line(
                timeline,
                x="elapsed_minutes",
                y="step",
                text="english_name",
                markers=True,
                title="Routine Timeline",
                hover_data=["intensity", "duration_minutes"],
            ),
            use_container_width=True,
        )

        focus_counts = (
            routine.assign(body_focus=routine["body_focus"].str.split("|"))
            .explode("body_focus")
            .groupby("body_focus", as_index=False)
            .size()
            .rename(columns={"size": "poses"})
            .sort_values("poses", ascending=False)
        )
        st.plotly_chart(
            px.bar(
                focus_counts,
                x="body_focus",
                y="poses",
                title="Body Focus Areas",
            ),
            use_container_width=True,
        )

with library_tab:
    st.header("Pose Library")

    search = st.text_input("Search poses", placeholder="Try hips, balance, or child's pose")
    level_filter = st.multiselect(
        "Filter by experience level",
        ["Beginner", "Intermediate", "Advanced"],
        default=["Beginner", "Intermediate", "Advanced"],
    )

    library = poses[poses["experience_level"].isin(level_filter)].copy()
    if search:
        search_value = search.lower()
        library = library[
            library.apply(
                lambda row: search_value
                in " ".join(row.astype(str).str.lower().tolist()),
                axis=1,
            )
        ]

    st.dataframe(
        library.drop(columns=["level_rank"]),
        use_container_width=True,
        hide_index=True,
    )

with data_tab:
    st.header("About the Data")
    st.markdown(
        """
        `yoga_poses.csv` is a synthetic dataset created for this MVP. It is designed
        to demonstrate deterministic routine generation, not to replace professional
        yoga instruction or clinical guidance.

        The most important safety field is `contraindications`. When a user selects
        a matching restriction, that pose is excluded before scoring or sequencing.
        """
    )

    st.subheader("Dataset Fields")
    st.dataframe(
        pd.DataFrame(
            {
                "Field": poses.columns.drop("level_rank"),
                "Purpose": [
                    "Stable pose identifier",
                    "English pose name",
                    "Sanskrit pose name",
                    "Routine section placement",
                    "Beginner, Intermediate, or Advanced",
                    "Low, Medium, or High",
                    "Pipe-separated goal tags used for scoring",
                    "Pipe-separated body focus tags used in charts",
                    "Pipe-separated hard-filter safety tags",
                    "Suggested safer variation",
                    "Optional props",
                    "Suggested pose duration in minutes",
                    "Short breathing cue",
                    "Plain-language description",
                ],
            }
        ),
        use_container_width=True,
        hide_index=True,
    )
