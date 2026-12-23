"""A shared, finite English vocabulary for model prompts and response validation."""
from .core import js


# Each option allows a reason grounded in the skill or the team's objective.
_GROUPS = (
    ("hold_position", ("Wait for the signal.", "Hold until the next update.")),
    ("explore_local", ("Search for a new sighting.", "Check the surrounding area.")),
    ("return_in_bounds", ("Move away from the boundary.", "Avoid leaving the arena.")),
    ("balance cover_landmark", ("Reduce the longest route.", "Cover a distinct landmark.")),
    ("near", ("Use the closest available target.", "Respect earlier claims.")),
    ("relay interval signal_target", ("Share a fresh sighting.", "Help a teammate regain contact.")),
    ("contact pursue_target", ("Follow a direct sighting.", "Close the distance.")),
    ("team also_radio follow_peer", ("Maintain contact.", "Use the latest available position.")),
    ("spread", ("Avoid duplicate pursuit.", "Cover an unclaimed target.")),
    ("evade_peer", ("Increase separation.", "Avoid a nearby pursuer.")),
    ("seek_food", ("Reach a food source.", "Reduce travel to food.")),
    ("seek_cover", ("Use the forest for cover.", "Break visual contact.")),
    ("priority", ("Follow the requested color order.", "Honor the first pickup instruction.")),
    ("balanced_cargo collect_treasure", ("Split the pickup routes.", "Avoid duplicate pickups.")),
    ("deliver deliver_treasure", ("Deliver the loaded package.", "Match the receiver color.")),
    ("dock meet_collector", ("Coordinate a handover.", "Wait for matching cargo.")),
    ("lure approach_decoy", ("Draw attention away from the goal.", "Maintain a decoy route.")),
    ("reach approach_goal", ("Reach the private goal.", "Keep one agent on the goal.")),
    ("infer_goal", ("Follow the visible approach.", "Check the inferred landmark.")),
    ("guide signal_goal", ("Share the assigned landmark.", "Guide the listener.")),
    ("listen follow_signal", ("Use the latest guidance.", "Follow the speaker's assignment.")),
    ("send encode_message", ("Transmit the assigned symbol.", "Start the symbol exchange.")),
    ("receive decode_message", ("Wait for the signal.", "Recover the received symbol.")),
    ("guess_message", ("Use the observer rule.", "Submit the fixed guess.")),
    ("slot take_formation_slot", ("Reach the assigned slot.", "Preserve formation spacing.")),
)
REASONS = {name: reasons for names, reasons in _GROUPS for name in names.split()}


def reasons_for(options):
    """Return only the permitted reason strings for each current option letter."""
    return {o["label"]: REASONS.get(o.get("tool") or o.get("skill"), ()) for o in options}


def response_rule(options):
    return (
        '\nReturn a single JSON object with exactly two fields, "label" and "why". '
        "Choose one label from the following map and copy one of its English reasons "
        'exactly into "why". Include punctuation. Do not add text. '
        + js(reasons_for(options))
    )
