"""Task and semantic role definitions for an independent point-mass implementation."""
TASKS = (
    "coverage",
    "pursuit_evasion",
    "guided_navigation",
    "private_communication",
    "circular_formation",
    "line_formation",
    "world_communication",
    "collection_delivery",
    "goal_concealment",
)
ROLES = {
    "coverage": ("searcher",) * 3,
    "pursuit_evasion": ("pursuer",) * 3 + ("evader",),
    "guided_navigation": ("speaker", "listener"),
    "private_communication": ("sender", "receiver", "observer"),
    "circular_formation": ("circle_member",) * 5,
    "line_formation": ("line_member",) * 5,
    "world_communication": ("leader", "pursuer", "pursuer", "forager", "forager"),
    "collection_delivery": ("collector", "collector", "red_deposit", "blue_deposit"),
    "goal_concealment": ("informed", "informed", "adversary"),
}
FIXED = ("observer", "evader", "forager", "adversary")
STILL = ("speaker", "sender", "receiver", "observer")
OBJECTIVE = {
    "coverage": "Cover all three landmarks. Keep one agent within 3 m of each landmark for three consecutive rounds. Check claims from teammates.",
    "pursuit_evasion": "Bring at least two pursuers within 6 m of the faster evader in the same round. Use local observations or current reports.",
    "guided_navigation": "As the speaker, send the assigned landmark. As the listener, follow the received signal and stay within 3 m for three rounds.",
    "private_communication": "Play three rounds with a four-symbol alphabet. The sender calls encode_message with its symbol. The receiver waits for a signal and calls decode_message.",
    "circular_formation": "Reach your assigned slot on a 22 m radius circle and stay within 3 m for three rounds.",
    "line_formation": "Reach your assigned slot on the 56 m line and stay strictly less than 3 m away for three rounds.",
    "world_communication": "Coordinate a leader and two pursuers to contact foragers. The leader can see into forest cover and report sightings. Foragers can use food and cover. Maximize the 24-round return.",
    "collection_delivery": "Deliver all four packages to matching receivers. Collectors carry one package at a time. Receivers may meet a compatible collector. Call the pickup or delivery skill to interact within 3 m.",
    "goal_concealment": "Send one informed agent to the private goal. The other may use a decoy landmark. Keep the opponent away from the true goal and maximize the 24-round return.",
}
SKILLS = {
    "hold_position": "Hold position",
    "explore_local": "Patrol the local area",
    "return_in_bounds": "Move away from the boundary",
    "cover_landmark": "Occupy a landmark",
    "pursue_target": "Follow a visible target",
    "follow_peer": "Follow a position report",
    "evade_peer": "Move away from a visible agent",
    "signal_goal": "Tell the listener the goal",
    "follow_signal": "Approach the received landmark",
    "encode_message": "Send a game symbol",
    "decode_message": "Receive a game symbol",
    "guess_message": "Submit a constant guess",
    "take_formation_slot": "Reach your assigned slot",
    "signal_target": "Report a visible target position",
    "seek_food": "Approach food",
    "seek_cover": "Enter forest cover",
    "collect_treasure": "Pick up a package",
    "deliver_treasure": "Deliver cargo to a receiver",
    "meet_collector": "Meet a collector carrying matching cargo",
    "approach_goal": "Approach the assigned goal",
    "approach_decoy": "Approach another landmark",
    "infer_goal": "Approach the inferred goal",
}
DT = 0.5
SENSE = 45.0
RADIO = 55.0
HORIZON = 24
