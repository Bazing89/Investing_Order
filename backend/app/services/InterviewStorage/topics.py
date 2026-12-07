"""The topics an interview covers for each role, at most 5 each."""

ROLE_TOPICS: dict[str, list[str]] = {
    "Business Development & Strategy": [
        "Deciding go/no-go on a pursuit",
        "Capture planning and pursuit strategy",
        "Client and executive relationships",
        "Teaming and partner selection",
        "Debriefs and lessons from wins and losses",
    ],
    "Regional Operations Director": [
        "Staffing across offices",
        "Measuring and improving utilization",
        "Office operations and performance",
        "Leadership development and succession",
        "Retention and culture",
    ],
}


def opening(topic: str) -> str:
    """The first question on a topic. The interview agent writes the follow-ups."""
    return f"Next topic: {topic}. Can you walk me through an example from your own work?"
