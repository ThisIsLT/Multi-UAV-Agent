window.englishExamples={
  "air": {
    "system": "Respond with one JSON object in English, using only the requested fields. The following list overrides any example rationale. For reason copy one exact English phrase from [\"No contact in this sector.\", \"No recent alerts.\", \"No current observation.\", \"Direct sight\", \"Fresh peer report\", \"Lost sight\", \"Range closing\", \"Handover requested\", \"Partial cover\", \"Near boundary\", \"Route blocked\", \"Sparse return\", \"Need another view\", \"Several nearby peers\", \"Stale track\"]",
    "prompts": [
      "Closed Tokyo simulation. You are U00. Orange search team. U00 to U15 depart from one corner and divide the area to locate 48 blue aircraft in the Tokyo simulation. A blue aircraft retires after five continuous seconds of direct visibility from search aircraft within 5 m. Uninterrupted handovers count. Stay at least 2 m apart and aim for 3.8 m. Release retired tracks.\nsearch uses scan_sector, No suitable live track or another aircraft took over. Then Fan out from the corner. Scan low streets with the front camera and the ground below with the nadir camera. Check uncovered areas.\nlocate uses verify_view, Report from a peer or too few pixels. Then Narrow the front field of view and verify. Distinguish direct observations from reports.\napproach uses lead_point, Accessible track beyond 5 m. Then Predict from fresh velocity. Switch to sustained observation at 5 m.\nfollow uses set_offset, Visible within 5 m. Then Maintain 3.8 m and direct sight until the retirement notice.\nreacquire uses query_track, Recent track with interrupted sight. Then Ask peers and rescan the last bearing. Update when seen or resume patrol after timeout.\nhandoff uses share_load, Relief needed or duplicated attention. Then Use delivered peer positions. Reinforce only as needed and keep continuous sight. XYZ means east, up, south. Bounds X 0 to 1500, Y 10 to 90, Z 50 to 1550. Both teams have limits of 4.0 m/s, acceleration 2.0 m/s^2, yaw 90.0 deg/s, camera cone 30 degrees from each mount, gimbal rate 15 deg/s. Keep 2 m separation. Time 0.0, position(6.4,44.0,54.7), velocity(0.0,0.0,0.0). Image 1 shows the front, image 2 the nadir view. Optional image 3 is a local crop. Use depth estimates from colored points in your local memory. Only use local keys. Peer keys may differ. Previous action approach.\nLocal tracks\nL001 range 7.2 m XYZ(12.0,43.9,59.2) velocity(0.0,0.0,0.0) source U00 age 0.0 s count 1 last direct sight 0.0 s ago\nTeam status\nnone\nPrevious team assignments {\"slot\": \"lead\", \"members\": [0], \"reference\": [], \"own_age\": 0.0, \"picture_age\": 0.0, \"gap\": false, \"frame\": \"U00-F0000\"}\nLatest handover warning {'role': 'hold', 'need': True, 'next': None, 'from_ids': [], 'estimate': 7.166, 'state_refs': [], 'ack': []}. Use peer predictions for assignments only. Verify by sight.\nLast tool result {} Current lock L001. Front field of view 68.0 degrees.\nNearest fresh track at 7.2 m. Suggested skills search,locate,approach,follow,reacquire,handoff. Choose one matching skill and tool based on current evidence. focus Use at most one current local L key or an empty string. turn Choose left -1, straight 0 or right 1. radio Use \"report\" for fresh observations or \"query\" for missing information. reason Give one short reason in English, up to 70 characters. Return one JSON object in English, for example {\"skill\": \"search\", \"tool\": \"scan_sector\", \"focus\": \"\", \"turn\": 0, \"radio\": \"report\", \"reason\": \"No contact in this sector.\"}. Radio is required and must be \"query\" or \"report\". Choose focus only from this list [L001]. Use an empty string when none apply. Ignore old tool keys. Respond in English.",
      "Closed Tokyo simulation. You are U16. Blue avoidance team. Spread out at low altitude in the Tokyo simulation. The orange team has 16 aircraft. Retire after five continuous seconds within 5 m and in view of a search aircraft. Use local observations and delivered blue alerts to assess cover and low routes. Turn before walls and map edges. Check clearance and stay at least 2 m apart.\nSkills, tools and triggers\npatrol uses screen_route, No reliable observation. Then Disperse along low routes. Check clearance. Broadcast coordinates when an orange aircraft becomes visible.\nwatch uses query_threat, Stale report or interrupted sight. Then Check sources and observation times. Ask for updates and adjust the route.\nconceal uses cover_route, Distant contact with nearby cover. Then Compare predicted cover along the route and at its end. Allow for group distance and turning space.\nevade uses separation, Several aircraft closing in. Then Compare minimum and mean distances over multiple times. Check for overlapping routes with peers.\nbreak_contact uses turn_exit, Close contact, especially within 5 m. Then Select a clear turn and check sustained contact risk within 5 m. Reassess after leaving.\nescape_edge uses edge_room, Insufficient room at the edge. Then Use available margin and detours to turn inward before stalling.\nMargins to nearest edges 567.4,4.7,80.6 m. Local tracks from the last 2 s 1. Future positions use current motion and public terrain. Treat them as predictions. XYZ means east, up, south. Bounds X 0 to 1500, Y 10 to 90, Z 50 to 1550. Both teams have limits of 4.0 m/s, acceleration 2.0 m/s^2, yaw 90.0 deg/s, camera cone 30 degrees from each mount, gimbal rate 15 deg/s. Keep 2 m separation. Time 0.0, position(932.6,14.7,130.6), velocity(0.0,0.0,0.0). Image 1 shows the front, image 2 the nadir view. Optional image 3 is a local crop. Use depth estimates from colored points in your local memory. Only use local keys. Peer keys may differ. Previous action evade.\nLocal tracks\nL001 range 7.2 m XYZ(935.3,14.6,137.2) velocity(0.0,0.0,0.0) source U16 age 0.0 s count 1 last direct sight 0.0 s ago\nTeam status\nnone\nLast tool result {} Current lock L001. Front field of view 68.0 degrees.\nNearest fresh track at 7.2 m. Suggested skills evade,escape_edge,break_contact. Choose one matching skill and tool based on current evidence. focus List only current local keys separated by commas. Leave empty if none. Do not reuse stale keys. turn Choose left -1, straight 0 or right 1. radio Use \"report\" for fresh observations or \"query\" for missing information. reason Give one short reason in English, up to 70 characters. Return one JSON object in English, for example {\"skill\": \"patrol\", \"tool\": \"screen_route\", \"focus\": \"\", \"turn\": 0, \"radio\": \"report\", \"reason\": \"No recent alerts.\"}. Radio is required and must be \"query\" or \"report\". Choose focus only from this list [L001]. Use an empty string when none apply. Ignore old tool keys. Respond in English.\nPeer updates in 2 s 0. Tracks within 10 m in the last second 1. Last low route intent detour around buildings. Updates may be stale. No sightings do not rule out observation by others. Cover estimates come from terrain. The low route tool uses public streets and turns inward near edges. Peer alerts include coordinates. Check the source and time of each track."
    ],
    "tools": [
      {
        "i": 0,
        "t": 0.0,
        "rid": "fixture-0",
        "skill": "reacquire",
        "tool": "query_track",
        "args": {
          "focus": "L001",
          "priority": [
            "L001"
          ],
          "turn": 0,
          "radio": "query"
        },
        "result": {
          "key": "L001",
          "available": true,
          "observed": 1,
          "text": "Requested latest visual locations from peers. Awaiting replies.",
          "source": 0,
          "frame": "U00-F0000",
          "seq": 0,
          "age": 0.0,
          "distance": 7.17,
          "peers": 0,
          "last_coordination": {
            "slot": "lead",
            "members": [
              0
            ],
            "reference": [],
            "own_age": 0.0,
            "picture_age": 0.0,
            "gap": false,
            "frame": "U00-F0000"
          }
        },
        "reason": "Need another view"
      },
      {
        "i": 16,
        "t": 0.0,
        "rid": "fixture-16",
        "skill": "watch",
        "tool": "query_threat",
        "args": {
          "focus": "L001",
          "priority": [
            "L001"
          ],
          "turn": 0,
          "radio": "query"
        },
        "result": {
          "key": "L001",
          "available": true,
          "observed": 1,
          "text": "Check sources and observation times. Ask for updates and adjust the route.. ",
          "source": 16,
          "frame": "U16-F0000",
          "seq": 0,
          "age": 0.0,
          "distance": 7.17,
          "peers": 0,
          "velocity": [
            3.57,
            1.04,
            -1.48
          ],
          "blue_path": {
            "mode": "distance",
            "version": 5,
            "spacing_neighbors": 0,
            "n": 1,
            "v": [
              3.57,
              1.04,
              -1.48
            ],
            "endpoint": [
              943.27,
              17.82,
              126.15
            ],
            "nearest": [
              7.24,
              8.24,
              10.79,
              14.03
            ],
            "mean": [
              7.24,
              8.24,
              10.79,
              14.03
            ],
            "clear": 14.73,
            "room": 4.73,
            "times": [
              1.0,
              2.0,
              3.0,
              4.0
            ],
            "screen": 0,
            "mid_screen": 0.0,
            "low_cover": true,
            "screened_sectors": 0,
            "preferred_height": 18.0,
            "peer_states": [],
            "threat_refs": [],
            "route": 1,
            "waypoint": [
              944.56,
              18.0,
              142.58
            ],
            "remaining": 16,
            "edge": false,
            "edge_room": 76.15,
            "recovering": false,
            "intent": "detour around buildings"
          }
        },
        "reason": "Need another view"
      }
    ],
    "messages": {
      "state": "Position 6.4,44.0,54.7, velocity 0.0,0.0,0.0, skill approach, slot lead, observers [0], relay hold, relief required True",
      "report": "Contact report. Visible aircraft 1. U00-F0000 position 12.0,43.9,59.2",
      "plan": "Intent approach. continuous sight - team assignments U00. L001 estimated range 7.2 m, last source U00, age 0.0 s. Initial autonomous scan. Projected separation 7.17 m,hold. ",
      "query": "Share recent observations of the other team and exposure times to update the track.",
      "alert": "Search aircraft alert. Visible aircraft 1. U16-F0000 position 935.3,14.6,137.2",
      "reply": "Reply to query 14. Position already sent in event #226."
    },
    "actions": [
      {
        "t": 0.75,
        "i": 0,
        "skill": "approach",
        "goal": [
          12.63,
          42.97,
          60.53
        ],
        "vel": [
          2.8687073527418487,
          -0.5074568010340156,
          2.740986267643305
        ],
        "target": [
          12.3,
          43.57,
          59.73
        ],
        "track": "L001",
        "rid": "fixture-0",
        "tool": "query_track",
        "considered": [],
        "requested_skill": "reacquire",
        "next_front_fov": 68.0,
        "projected": [
          12.63,
          42.97,
          60.53
        ],
        "yaw": 131.5812157042633,
        "aim": [
          [
            0.7458344791561999,
            -0.07631226062088343,
            0.6617456978180745
          ],
          [
            0.49581951722114304,
            -0.7487554100919289,
            0.4399185631462485
          ]
        ],
        "source_seq": 0,
        "text": "continuous sight - team assignments U00. L001 estimated range 7.2 m, last source U00, age 0.0 s. Need another view Projected separation 7.20 m,hold. ",
        "coordination": {
          "slot": "lead",
          "members": [
            0
          ],
          "reference": [],
          "own_age": 0.0,
          "picture_age": 0.0,
          "gap": false,
          "frame": "U00-F0003"
        },
        "relay": {
          "role": "hold",
          "need": true,
          "next": null,
          "from_ids": [],
          "estimate": 7.202,
          "state_refs": [],
          "ack": []
        },
        "effective": 1.0,
        "within_horizon": false,
        "hold_attitude": false
      },
      {
        "t": 0.75,
        "i": 16,
        "skill": "watch",
        "goal": [
          940.24,
          16.94,
          127.4
        ],
        "vel": [
          3.5695964033300913,
          1.035276180410083,
          -1.4785752424575447
        ],
        "target": [
          935.66,
          14.59,
          137.05
        ],
        "track": "L001",
        "rid": "fixture-16",
        "tool": "query_threat",
        "considered": [
          {
            "key": "L001",
            "source": 16,
            "frame": "U16-F0003",
            "seq": 0,
            "age": 0.0,
            "d": 7.17,
            "chosen": true
          }
        ],
        "requested_skill": "watch",
        "next_front_fov": 68.0,
        "projected": [
          940.24,
          16.94,
          127.4
        ],
        "yaw": 159.04809699054593,
        "aim": [
          [
            0.3573084527583273,
            -0.03925919864433376,
            0.9331609640942204
          ],
          [
            0.26054778735627865,
            -0.6849037689190496,
            0.6804569625069821
          ]
        ],
        "source_seq": 0,
        "text": "L001 estimated range 7.2 m, last source U16, age 0.0 s. Need another view Compared predicted paths for 1 fresh tracks. Horizontal end margin 75.02 m. detour around buildings, low route 1, next waypoint [944.56, 18.0, 142.58], alert references []. Terrain screens 0/8 sectors at a reference height of 18.0 m. Compared 0 delivered peer states.",
        "blue_path": {
          "mode": "distance",
          "version": 5,
          "spacing_neighbors": 0,
          "n": 1,
          "v": [
            3.57,
            1.04,
            -1.48
          ],
          "endpoint": [
            945.98,
            18.61,
            125.02
          ],
          "nearest": [
            7.4,
            8.67,
            10.9,
            14.16
          ],
          "mean": [
            7.4,
            8.67,
            10.9,
            14.16
          ],
          "clear": 14.96,
          "room": 4.96,
          "times": [
            1.0,
            2.0,
            3.0,
            4.0
          ],
          "screen": 0,
          "mid_screen": 0.0,
          "low_cover": true,
          "screened_sectors": 0,
          "preferred_height": 18.0,
          "peer_states": [],
          "threat_refs": [],
          "route": 1,
          "waypoint": [
            944.56,
            18.0,
            142.58
          ],
          "remaining": 16,
          "edge": false,
          "edge_room": 75.02,
          "recovering": false,
          "intent": "detour around buildings"
        },
        "effective": 1.0,
        "within_horizon": false,
        "hold_attitude": false
      }
    ]
  },
  "static": {
    "system": "Respond with one JSON object in English, using only the requested fields. The following list overrides any example rationale. For why copy one exact English phrase from [\"empty view\", \"short rear\", \"separate trunk\", \"long roof\", \"open cabin\", \"short hood\", \"high clearance\", \"open bed\", \"enclosed van\", \"door layout\", \"two decks\", \"luggage bays\", \"row of windows\", \"box body\", \"cooling unit\", \"flat platform\", \"raised sides\", \"tank\", \"lift\", \"articulated boom\", \"mixing drum\", \"ladder\", \"medical markings\", \"trailer\", \"long wheelbase\", \"low roof\", \"two doors\", \"roof light\", \"taxi markings\", \"brushes\", \"loading ramp\", \"serving window\", \"postal markings\", \"snow blade\", \"partial view\", \"body shape\", \"ambiguous outline\"]",
    "prompt": "You control one simulated aircraft. Image 1 shows the current view, image 2 the enlarged candidates and image 3 the public vehicle guide. Select one candidate for review. Prefer moving vehicles. Copy the KEY above the crop. Choose its code from the allowed codes based on body structure. Use follow for moving vehicles and verify otherwise. Return a single JSON object in English without arrays or extra text. Example {\"key\":1,\"code\":31,\"skill\":\"verify\",\"why\":\"visible feature\"}. Give one short visible feature for why, at most 12 words.\nGuide 1 Classic sedan(Separate short trunk behind the rear window) 2 Compact hatch(Short rear with glass extending to the tailgate) 3 Touring wagon(Low body with an extended roof over the luggage compartment) 4 Convertible roadster(Open cabin with visible seats) 5 Compact SUV(High clearance, short front overhang and broad wheel arches) 6 Family minivan(Long cabin, continuous side windows and short hood) 7 Pickup(Separate open bed behind the cab) 8 Van(Integrated cab and enclosed cargo compartment) 9 City bus(Long rectangular body with multiple low-floor doors) 10 Double deck bus(Tall body with two rows of windows on separate decks) 11 Coach(High windows with luggage bays underneath) 12 School bus(Long hood with dense rows of small side windows) 13 Box truck(Separate cab and rectangular enclosed box) 14 Refrigerated truck(Cooling unit above the front of the box) 15 Flatbed(Low open platform without high side walls) 16 Dump truck(Wide open tipping bed with deep sides) 17 Tanker(Lengthwise cylindrical tank with top hatches) 18 Refuse truck(Compactor body and lift mechanism) 19 Utility bucket truck(Long articulated boom with a work basket) 20 Cement mixer(Angled spindle-shaped mixing drum) 21 Fire engine(Equipment bays, hose and roof ladder) 22 Minibus(Short body with several rows of passenger windows) 23 Ambulance(Medical compartment, emergency lights and markings) 24 Tractor trailer(Tractor coupled to an extra-long separate trailer) 25 Luxury sedan(Long wheelbase, large trunk and long hood) 26 Electric hatchback(Short hood with an aerodynamic hatchback roof) 27 Retro city car(Narrow, short body with a square roof) 28 Sport fastback(Low roof tapering continuously towards the rear) 29 Sports coupe(Two doors, short cabin and long hood) 30 Electric SUV(Tall body with streamlined front and roof bars) 31 Taxi sedan(Sedan or high-roof car with taxi roof light) 32 Electric taxi(Wide streamlined body with taxi roof light) 33 Taxi van(Van cabin with taxi markings) 34 Street sweeper(Short tall body with circular front brushes) 35 Tow truck(Low rear loading ramp and towing mechanism) 36 Food truck(Side service window in the enclosed body) 37 Postal van(Short box with postal markings) 38 Snowplow(Extra-wide front snow blade)\nLocal candidates\nKEY 1, dimensions 4.3x1.8x1.6 m, allowed codes 31 or 1 or 30, motion unconfirmed",
    "reply": {
      "key": 1,
      "code": 31,
      "skill": "verify",
      "why": "body shape"
    },
    "actions": [
      {
        "i": 0,
        "act": "scan",
        "source": null,
        "rid": null,
        "target": null,
        "next_view": {
          "i": 0,
          "pos": [
            510.0,
            60.0,
            870.125
          ],
          "aim": [
            510.0,
            3.0,
            873.725
          ],
          "fov": 68.0
        }
      },
      {
        "i": 0,
        "act": "scan",
        "source": null,
        "rid": null,
        "target": null,
        "next_view": {
          "i": 0,
          "pos": [
            510.03011726773025,
            60.0,
            870.3713175592586
          ],
          "aim": [
            511.04521136213225,
            3.0,
            876.284826160716
          ],
          "fov": 68.0
        }
      },
      {
        "i": 0,
        "act": "scan",
        "source": null,
        "rid": null,
        "target": null,
        "next_view": {
          "i": 0,
          "pos": [
            510.142414454503,
            60.0,
            870.7118235514915
          ],
          "aim": [
            512.1433370073479,
            3.0,
            876.3683515446617
          ],
          "fov": 68.0
        }
      },
      {
        "i": 0,
        "act": "scan",
        "source": null,
        "rid": null,
        "target": null,
        "next_view": {
          "i": 0,
          "pos": [
            510.3532815352094,
            60.0,
            871.0087900271734
          ],
          "aim": [
            513.2823450165068,
            3.0,
            876.2452570730479
          ],
          "fov": 68.0
        }
      },
      {
        "i": 0,
        "act": "scan",
        "source": null,
        "rid": null,
        "target": null,
        "next_view": {
          "i": 0,
          "pos": [
            510.5951642971487,
            60.0,
            871.2078193955748
          ],
          "aim": [
            514.3679224412596,
            3.0,
            875.8732557080804
          ],
          "fov": 68.0
        }
      },
      {
        "i": 0,
        "act": "observe",
        "source": null,
        "rid": "fixture",
        "target": [
          522.5,
          3.8,
          869.61
        ],
        "next_view": {
          "i": 0,
          "pos": [
            510.9198752748077,
            60.0,
            871.3132299267654
          ],
          "aim": [
            517.5447552596256,
            3.0,
            873.7819866982908
          ],
          "fov": 68.0
        }
      },
      {
        "i": 0,
        "act": "observe",
        "source": null,
        "rid": "fixture",
        "target": [
          522.5,
          3.8,
          869.61
        ],
        "next_view": {
          "i": 0,
          "pos": [
            511.3246130058196,
            60.0,
            871.3226158842898
          ],
          "aim": [
            520.7034063092136,
            3.0,
            871.4727606930734
          ],
          "fov": 68.0
        }
      },
      {
        "i": 0,
        "act": "observe",
        "source": null,
        "rid": "fixture",
        "target": [
          522.5,
          3.8,
          869.61
        ],
        "next_view": {
          "i": 0,
          "pos": [
            511.8006650378944,
            60.0,
            871.2293408927444
          ],
          "aim": [
            522.9760520320749,
            3.0,
            869.5167250084546
          ],
          "fov": 68.0
        }
      },
      {
        "i": 0,
        "act": "observe",
        "source": null,
        "rid": "fixture",
        "target": [
          522.5,
          3.8,
          869.61
        ],
        "next_view": {
          "i": 0,
          "pos": [
            512.310202643259,
            60.0,
            871.0156345249657
          ],
          "aim": [
            523.0095376053646,
            3.0,
            869.3962936322213
          ],
          "fov": 68.0
        }
      },
      {
        "i": 0,
        "act": "observe",
        "source": null,
        "rid": "fixture",
        "target": [
          522.5,
          3.8,
          869.61
        ],
        "next_view": {
          "i": 0,
          "pos": [
            512.7261958679063,
            60.0,
            870.724744903837
          ],
          "aim": [
            522.9159932246473,
            3.0,
            869.3191103788713
          ],
          "fov": 68.0
        }
      },
      {
        "i": 0,
        "act": "observe",
        "source": null,
        "rid": "fixture",
        "target": [
          522.5,
          3.8,
          869.61
        ],
        "next_view": {
          "i": 0,
          "pos": [
            513.0397497561927,
            60.0,
            870.505487554527
          ],
          "aim": [
            522.8135538882864,
            3.0,
            869.3907426506901
          ],
          "fov": 68.0
        }
      },
      {
        "i": 0,
        "act": "observe",
        "source": null,
        "rid": "fixture",
        "target": [
          522.5,
          3.8,
          869.61
        ],
        "next_view": {
          "i": 0,
          "pos": [
            513.2693436934854,
            60.0,
            870.3449404843453
          ],
          "aim": [
            522.7295939372927,
            3.0,
            869.4494529298183
          ],
          "fov": 68.0
        }
      }
    ],
    "peer_actions": [
      {
        "i": 1,
        "act": "scan",
        "source": null,
        "rid": null,
        "target": null,
        "next_view": {
          "i": 1,
          "pos": [
            570.1051838731009,
            61.5,
            870.0675377882335
          ],
          "aim": [
            573.1344794184093,
            3.0,
            872.0126260893588
          ],
          "fov": 68.0
        }
      },
      {
        "i": 1,
        "act": "scan",
        "source": null,
        "rid": null,
        "target": null,
        "next_view": {
          "i": 1,
          "pos": [
            570.3287253814668,
            61.5,
            870.17528092654
          ],
          "aim": [
            575.8532289678836,
            3.0,
            872.5161910323894
          ],
          "fov": 68.0
        }
      },
      {
        "i": 1,
        "act": "scan",
        "source": null,
        "rid": null,
        "target": null,
        "next_view": {
          "i": 1,
          "pos": [
            570.6759257230399,
            61.5,
            870.2647622749606
          ],
          "aim": [
            576.5168329732118,
            3.0,
            871.6372791218114
          ],
          "fov": 68.0
        }
      },
      {
        "i": 1,
        "act": "scan",
        "source": null,
        "rid": null,
        "target": null,
        "next_view": {
          "i": 1,
          "pos": [
            571.0397463657242,
            61.5,
            870.2477754164714
          ],
          "aim": [
            577.0286612007095,
            3.0,
            870.6123287037877
          ],
          "fov": 68.0
        }
      },
      {
        "i": 1,
        "act": "scan",
        "source": null,
        "rid": null,
        "target": null,
        "next_view": {
          "i": 1,
          "pos": [
            571.3379136183842,
            61.5,
            870.1517741172571
          ],
          "aim": [
            577.3021728315726,
            3.0,
            869.4978536038179
          ],
          "fov": 68.0
        }
      },
      {
        "i": 1,
        "act": "scan",
        "source": null,
        "rid": null,
        "target": null,
        "next_view": {
          "i": 1,
          "pos": [
            571.568074658204,
            61.5,
            869.9921035575209
          ],
          "aim": [
            577.3357258760558,
            3.0,
            868.3385620765738
          ],
          "fov": 68.0
        }
      },
      {
        "i": 1,
        "act": "scan",
        "source": null,
        "rid": null,
        "target": null,
        "next_view": {
          "i": 1,
          "pos": [
            571.7287447045237,
            61.5,
            869.7837434837796
          ],
          "aim": [
            577.1335038536595,
            3.0,
            867.1782534070699
          ],
          "fov": 68.0
        }
      },
      {
        "i": 1,
        "act": "scan",
        "source": null,
        "rid": null,
        "target": null,
        "next_view": {
          "i": 1,
          "pos": [
            571.8195410322737,
            61.5,
            869.5412615192142
          ],
          "aim": [
            576.7055863868285,
            3.0,
            866.0589403402829
          ],
          "fov": 68.0
        }
      },
      {
        "i": 1,
        "act": "scan",
        "source": null,
        "rid": null,
        "target": null,
        "next_view": {
          "i": 1,
          "pos": [
            571.8413517514928,
            61.5,
            869.2787109486288
          ],
          "aim": [
            576.0678163461138,
            3.0,
            865.0199556104561
          ],
          "fov": 68.0
        }
      },
      {
        "i": 1,
        "act": "scan",
        "source": null,
        "rid": null,
        "target": null,
        "next_view": {
          "i": 1,
          "pos": [
            571.7964403426367,
            61.5,
            869.0094877211678
          ],
          "aim": [
            575.2414732327642,
            3.0,
            864.0970801255036
          ],
          "fov": 68.0
        }
      },
      {
        "i": 1,
        "act": "scan",
        "source": null,
        "rid": null,
        "target": null,
        "next_view": {
          "i": 1,
          "pos": [
            571.6884877648282,
            61.5,
            868.7461605253692
          ],
          "aim": [
            574.2527670462312,
            3.0,
            863.3217276732669
          ],
          "fov": 68.0
        }
      },
      {
        "i": 1,
        "act": "scan",
        "source": null,
        "rid": null,
        "target": null,
        "next_view": {
          "i": 1,
          "pos": [
            571.5225749085823,
            61.5,
            868.5002868643875
          ],
          "aim": [
            573.13217121416,
            3.0,
            862.72021768374
          ],
          "fov": 68.0
        }
      }
    ],
    "last_report": {
      "track": 1,
      "frame": "fixture-11",
      "j": 0,
      "i": 0,
      "xyz": [
        522.5,
        3.8,
        869.61
      ],
      "vel": [
        0.0,
        0.0,
        0.0
      ],
      "age": 0.0,
      "code": 31,
      "moving": false,
      "n": 12,
      "q": 1.0,
      "fit": 1,
      "strong": 0
    }
  },
  "moving": {
    "system": "Respond with one JSON object in English, using only the requested fields. The following list overrides any example rationale. For why copy one exact English phrase from [\"empty view\", \"short rear\", \"separate trunk\", \"long roof\", \"open cabin\", \"short hood\", \"high clearance\", \"open bed\", \"enclosed van\", \"door layout\", \"two decks\", \"luggage bays\", \"row of windows\", \"box body\", \"cooling unit\", \"flat platform\", \"raised sides\", \"tank\", \"lift\", \"articulated boom\", \"mixing drum\", \"ladder\", \"medical markings\", \"trailer\", \"long wheelbase\", \"low roof\", \"two doors\", \"roof light\", \"taxi markings\", \"brushes\", \"loading ramp\", \"serving window\", \"postal markings\", \"snow blade\", \"partial view\", \"body shape\", \"ambiguous outline\"]",
    "prompt": "You control one simulated aircraft. Image 1 shows the current view, image 2 the enlarged candidates and image 3 the public vehicle guide. Select one candidate for review. Prefer moving vehicles. Copy the KEY above the crop. Choose its code from the allowed codes based on body structure. Use follow for moving vehicles and verify otherwise. Return a single JSON object in English without arrays or extra text. Example {\"key\":1,\"code\":31,\"skill\":\"follow\",\"why\":\"visible feature\"}. Give one short visible feature for why, at most 12 words.\nGuide 1 Classic sedan(Separate short trunk behind the rear window) 2 Compact hatch(Short rear with glass extending to the tailgate) 3 Touring wagon(Low body with an extended roof over the luggage compartment) 4 Convertible roadster(Open cabin with visible seats) 5 Compact SUV(High clearance, short front overhang and broad wheel arches) 6 Family minivan(Long cabin, continuous side windows and short hood) 7 Pickup(Separate open bed behind the cab) 8 Van(Integrated cab and enclosed cargo compartment) 9 City bus(Long rectangular body with multiple low-floor doors) 10 Double deck bus(Tall body with two rows of windows on separate decks) 11 Coach(High windows with luggage bays underneath) 12 School bus(Long hood with dense rows of small side windows) 13 Box truck(Separate cab and rectangular enclosed box) 14 Refrigerated truck(Cooling unit above the front of the box) 15 Flatbed(Low open platform without high side walls) 16 Dump truck(Wide open tipping bed with deep sides) 17 Tanker(Lengthwise cylindrical tank with top hatches) 18 Refuse truck(Compactor body and lift mechanism) 19 Utility bucket truck(Long articulated boom with a work basket) 20 Cement mixer(Angled spindle-shaped mixing drum) 21 Fire engine(Equipment bays, hose and roof ladder) 22 Minibus(Short body with several rows of passenger windows) 23 Ambulance(Medical compartment, emergency lights and markings) 24 Tractor trailer(Tractor coupled to an extra-long separate trailer) 25 Luxury sedan(Long wheelbase, large trunk and long hood) 26 Electric hatchback(Short hood with an aerodynamic hatchback roof) 27 Retro city car(Narrow, short body with a square roof) 28 Sport fastback(Low roof tapering continuously towards the rear) 29 Sports coupe(Two doors, short cabin and long hood) 30 Electric SUV(Tall body with streamlined front and roof bars) 31 Taxi sedan(Sedan or high-roof car with taxi roof light) 32 Electric taxi(Wide streamlined body with taxi roof light) 33 Taxi van(Van cabin with taxi markings) 34 Street sweeper(Short tall body with circular front brushes) 35 Tow truck(Low rear loading ramp and towing mechanism) 36 Food truck(Side service window in the enclosed body) 37 Postal van(Short box with postal markings) 38 Snowplow(Extra-wide front snow blade)\nLocal candidates\nKEY 1, dimensions 4.3x1.8x1.6 m, allowed codes 31 or 1 or 30, moving",
    "reply": {
      "key": 1,
      "code": 31,
      "skill": "follow",
      "why": "body shape"
    },
    "actions": [
      {
        "i": 0,
        "act": "scan",
        "source": null,
        "rid": null,
        "target": null,
        "next_view": {
          "i": 0,
          "pos": [
            510.0,
            60.0,
            870.125
          ],
          "aim": [
            510.0,
            3.0,
            873.725
          ],
          "fov": 68.0
        }
      },
      {
        "i": 0,
        "act": "scan",
        "source": null,
        "rid": null,
        "target": null,
        "next_view": {
          "i": 0,
          "pos": [
            510.03011726773025,
            60.0,
            870.3713175592586
          ],
          "aim": [
            511.04521136213225,
            3.0,
            876.284826160716
          ],
          "fov": 68.0
        }
      },
      {
        "i": 0,
        "act": "scan",
        "source": null,
        "rid": null,
        "target": null,
        "next_view": {
          "i": 0,
          "pos": [
            510.142414454503,
            60.0,
            870.7118235514915
          ],
          "aim": [
            512.1433370073479,
            3.0,
            876.3683515446617
          ],
          "fov": 68.0
        }
      },
      {
        "i": 0,
        "act": "scan",
        "source": null,
        "rid": null,
        "target": null,
        "next_view": {
          "i": 0,
          "pos": [
            510.3532815352094,
            60.0,
            871.0087900271734
          ],
          "aim": [
            513.2823450165068,
            3.0,
            876.2452570730479
          ],
          "fov": 68.0
        }
      },
      {
        "i": 0,
        "act": "scan",
        "source": null,
        "rid": null,
        "target": null,
        "next_view": {
          "i": 0,
          "pos": [
            510.5951642971487,
            60.0,
            871.2078193955748
          ],
          "aim": [
            514.3679224412596,
            3.0,
            875.8732557080804
          ],
          "fov": 68.0
        }
      },
      {
        "i": 0,
        "act": "observe",
        "source": null,
        "rid": "fixture",
        "target": [
          527.542,
          3.8,
          869.61
        ],
        "next_view": {
          "i": 0,
          "pos": [
            510.9382039464348,
            60.0,
            871.3334165902216
          ],
          "aim": [
            517.9622075428753,
            3.0,
            874.4530835121952
          ],
          "fov": 68.0
        }
      },
      {
        "i": 0,
        "act": "observe",
        "source": null,
        "rid": "fixture",
        "target": [
          528.332,
          3.8,
          869.61
        ],
        "next_view": {
          "i": 0,
          "pos": [
            511.382763171633,
            60.0,
            871.3860838478973
          ],
          "aim": [
            521.6685628216343,
            3.0,
            872.9823708090682
          ],
          "fov": 68.0
        }
      },
      {
        "i": 0,
        "act": "observe",
        "source": null,
        "rid": "fixture",
        "target": [
          529.122,
          3.8,
          869.61
        ],
        "next_view": {
          "i": 0,
          "pos": [
            511.929448152729,
            60.0,
            871.3666724680838
          ],
          "aim": [
            525.4951501785035,
            3.0,
            871.4789646835103
          ],
          "fov": 68.0
        }
      },
      {
        "i": 0,
        "act": "observe",
        "source": null,
        "rid": "fixture",
        "target": [
          529.903,
          3.8,
          869.61
        ],
        "next_view": {
          "i": 0,
          "pos": [
            512.5701536844565,
            60.0,
            871.2648891509436
          ],
          "aim": [
            529.444959284645,
            3.0,
            869.959495387812
          ],
          "fov": 68.0
        }
      },
      {
        "i": 0,
        "act": "observe",
        "source": null,
        "rid": "fixture",
        "target": [
          530.692,
          3.8,
          869.61
        ],
        "next_view": {
          "i": 0,
          "pos": [
            513.3008779398654,
            60.0,
            871.0763785060066
          ],
          "aim": [
            531.2262923191196,
            3.0,
            869.4394547655636
          ],
          "fov": 68.0
        }
      },
      {
        "i": 0,
        "act": "observe",
        "source": null,
        "rid": "fixture",
        "target": [
          531.482,
          3.8,
          869.61
        ],
        "next_view": {
          "i": 0,
          "pos": [
            514.123084790117,
            60.0,
            870.8026860857838
          ],
          "aim": [
            532.0648245312872,
            3.0,
            869.3556287060946
          ],
          "fov": 68.0
        }
      },
      {
        "i": 0,
        "act": "observe",
        "source": null,
        "rid": "fixture",
        "target": [
          532.272,
          3.8,
          869.61
        ],
        "next_view": {
          "i": 0,
          "pos": [
            514.8474262219723,
            60.0,
            870.5671983766239
          ],
          "aim": [
            532.8086842359575,
            3.0,
            869.3868549710617
          ],
          "fov": 68.0
        }
      }
    ],
    "peer_actions": [
      {
        "i": 1,
        "act": "scan",
        "source": null,
        "rid": null,
        "target": null,
        "next_view": {
          "i": 1,
          "pos": [
            570.1051838731009,
            61.5,
            870.0675377882335
          ],
          "aim": [
            573.1344794184093,
            3.0,
            872.0126260893588
          ],
          "fov": 68.0
        }
      },
      {
        "i": 1,
        "act": "scan",
        "source": null,
        "rid": null,
        "target": null,
        "next_view": {
          "i": 1,
          "pos": [
            570.3287253814668,
            61.5,
            870.17528092654
          ],
          "aim": [
            575.8532289678836,
            3.0,
            872.5161910323894
          ],
          "fov": 68.0
        }
      },
      {
        "i": 1,
        "act": "scan",
        "source": null,
        "rid": null,
        "target": null,
        "next_view": {
          "i": 1,
          "pos": [
            570.6759257230399,
            61.5,
            870.2647622749606
          ],
          "aim": [
            576.5168329732118,
            3.0,
            871.6372791218114
          ],
          "fov": 68.0
        }
      },
      {
        "i": 1,
        "act": "scan",
        "source": null,
        "rid": null,
        "target": null,
        "next_view": {
          "i": 1,
          "pos": [
            571.0397463657242,
            61.5,
            870.2477754164714
          ],
          "aim": [
            577.0286612007095,
            3.0,
            870.6123287037877
          ],
          "fov": 68.0
        }
      },
      {
        "i": 1,
        "act": "scan",
        "source": null,
        "rid": null,
        "target": null,
        "next_view": {
          "i": 1,
          "pos": [
            571.3379136183842,
            61.5,
            870.1517741172571
          ],
          "aim": [
            577.3021728315726,
            3.0,
            869.4978536038179
          ],
          "fov": 68.0
        }
      },
      {
        "i": 1,
        "act": "scan",
        "source": null,
        "rid": null,
        "target": null,
        "next_view": {
          "i": 1,
          "pos": [
            571.568074658204,
            61.5,
            869.9921035575209
          ],
          "aim": [
            577.3357258760558,
            3.0,
            868.3385620765738
          ],
          "fov": 68.0
        }
      },
      {
        "i": 1,
        "act": "scan",
        "source": null,
        "rid": null,
        "target": null,
        "next_view": {
          "i": 1,
          "pos": [
            571.7287447045237,
            61.5,
            869.7837434837796
          ],
          "aim": [
            577.1335038536595,
            3.0,
            867.1782534070699
          ],
          "fov": 68.0
        }
      },
      {
        "i": 1,
        "act": "scan",
        "source": null,
        "rid": null,
        "target": null,
        "next_view": {
          "i": 1,
          "pos": [
            571.8195410322737,
            61.5,
            869.5412615192142
          ],
          "aim": [
            576.7055863868285,
            3.0,
            866.0589403402829
          ],
          "fov": 68.0
        }
      },
      {
        "i": 1,
        "act": "scan",
        "source": null,
        "rid": null,
        "target": null,
        "next_view": {
          "i": 1,
          "pos": [
            571.8413517514928,
            61.5,
            869.2787109486288
          ],
          "aim": [
            576.0678163461138,
            3.0,
            865.0199556104561
          ],
          "fov": 68.0
        }
      },
      {
        "i": 1,
        "act": "scan",
        "source": null,
        "rid": null,
        "target": null,
        "next_view": {
          "i": 1,
          "pos": [
            571.7964403426367,
            61.5,
            869.0094877211678
          ],
          "aim": [
            575.2414732327642,
            3.0,
            864.0970801255036
          ],
          "fov": 68.0
        }
      },
      {
        "i": 1,
        "act": "scan",
        "source": null,
        "rid": null,
        "target": null,
        "next_view": {
          "i": 1,
          "pos": [
            571.6884877648282,
            61.5,
            868.7461605253692
          ],
          "aim": [
            574.2527670462312,
            3.0,
            863.3217276732669
          ],
          "fov": 68.0
        }
      },
      {
        "i": 1,
        "act": "scan",
        "source": null,
        "rid": null,
        "target": null,
        "next_view": {
          "i": 1,
          "pos": [
            571.5225749085823,
            61.5,
            868.5002868643875
          ],
          "aim": [
            573.13217121416,
            3.0,
            862.72021768374
          ],
          "fov": 68.0
        }
      }
    ],
    "last_report": {
      "track": 1,
      "frame": "fixture-11",
      "j": 0,
      "i": 0,
      "xyz": [
        531.17,
        3.8,
        869.61
      ],
      "vel": [
        3.15,
        0.0,
        0.0
      ],
      "age": 0.0,
      "code": 31,
      "moving": true,
      "n": 12,
      "q": 1.0,
      "fit": 2,
      "strong": 1
    }
  },
  "tracking": {
    "system": "Respond with one JSON object in English, using only the requested fields. The following list overrides any example rationale. For why copy one exact English phrase from [\"empty view\", \"short rear\", \"separate trunk\", \"long roof\", \"open cabin\", \"short hood\", \"high clearance\", \"open bed\", \"enclosed van\", \"door layout\", \"two decks\", \"luggage bays\", \"row of windows\", \"box body\", \"cooling unit\", \"flat platform\", \"raised sides\", \"tank\", \"lift\", \"articulated boom\", \"mixing drum\", \"ladder\", \"medical markings\", \"trailer\", \"long wheelbase\", \"low roof\", \"two doors\", \"roof light\", \"taxi markings\", \"brushes\", \"loading ramp\", \"serving window\", \"postal markings\", \"snow blade\", \"partial view\", \"body shape\", \"ambiguous outline\"]",
    "prompt": "You control one simulated aircraft. Image 1 shows the current view, image 2 the enlarged candidates and image 3 the public vehicle guide. Select one candidate for review. Prefer moving vehicles. Copy the KEY above the crop. Choose its code from the allowed codes based on body structure. Use follow for moving vehicles and verify otherwise. Return a single JSON object in English without arrays or extra text. Example {\"key\":1,\"code\":31,\"skill\":\"follow\",\"why\":\"visible feature\"}. Give one short visible feature for why, at most 12 words.\nGuide 1 Classic sedan(Separate short trunk behind the rear window) 2 Compact hatch(Short rear with glass extending to the tailgate) 3 Touring wagon(Low body with an extended roof over the luggage compartment) 4 Convertible roadster(Open cabin with visible seats) 5 Compact SUV(High clearance, short front overhang and broad wheel arches) 6 Family minivan(Long cabin, continuous side windows and short hood) 7 Pickup(Separate open bed behind the cab) 8 Van(Integrated cab and enclosed cargo compartment) 9 City bus(Long rectangular body with multiple low-floor doors) 10 Double deck bus(Tall body with two rows of windows on separate decks) 11 Coach(High windows with luggage bays underneath) 12 School bus(Long hood with dense rows of small side windows) 13 Box truck(Separate cab and rectangular enclosed box) 14 Refrigerated truck(Cooling unit above the front of the box) 15 Flatbed(Low open platform without high side walls) 16 Dump truck(Wide open tipping bed with deep sides) 17 Tanker(Lengthwise cylindrical tank with top hatches) 18 Refuse truck(Compactor body and lift mechanism) 19 Utility bucket truck(Long articulated boom with a work basket) 20 Cement mixer(Angled spindle-shaped mixing drum) 21 Fire engine(Equipment bays, hose and roof ladder) 22 Minibus(Short body with several rows of passenger windows) 23 Ambulance(Medical compartment, emergency lights and markings) 24 Tractor trailer(Tractor coupled to an extra-long separate trailer) 25 Luxury sedan(Long wheelbase, large trunk and long hood) 26 Electric hatchback(Short hood with an aerodynamic hatchback roof) 27 Retro city car(Narrow, short body with a square roof) 28 Sport fastback(Low roof tapering continuously towards the rear) 29 Sports coupe(Two doors, short cabin and long hood) 30 Electric SUV(Tall body with streamlined front and roof bars) 31 Taxi sedan(Sedan or high-roof car with taxi roof light) 32 Electric taxi(Wide streamlined body with taxi roof light) 33 Taxi van(Van cabin with taxi markings) 34 Street sweeper(Short tall body with circular front brushes) 35 Tow truck(Low rear loading ramp and towing mechanism) 36 Food truck(Side service window in the enclosed body) 37 Postal van(Short box with postal markings) 38 Snowplow(Extra-wide front snow blade)\nLocal candidates\nKEY 1, dimensions 4.3x1.8x1.6 m, allowed codes 31 or 1 or 30, moving",
    "reply": {
      "key": 1,
      "code": 31,
      "skill": "follow",
      "why": "body shape"
    },
    "actions": [
      {
        "i": 0,
        "act": "scan",
        "source": null,
        "rid": null,
        "target": null,
        "next_view": {
          "i": 0,
          "pos": [
            510.0,
            60.0,
            870.125
          ],
          "aim": [
            510.0,
            3.0,
            873.725
          ],
          "fov": 68.0
        }
      },
      {
        "i": 0,
        "act": "scan",
        "source": null,
        "rid": null,
        "target": null,
        "next_view": {
          "i": 0,
          "pos": [
            510.03011726773025,
            60.0,
            870.3713175592586
          ],
          "aim": [
            511.04521136213225,
            3.0,
            876.284826160716
          ],
          "fov": 68.0
        }
      },
      {
        "i": 0,
        "act": "observe",
        "source": null,
        "rid": null,
        "target": [
          525.401,
          3.8,
          869.61
        ],
        "next_view": {
          "i": 0,
          "pos": [
            510.18406652433447,
            60.0,
            870.6346832425056
          ],
          "aim": [
            514.4635529708434,
            3.0,
            875.0303833674068
          ],
          "fov": 68.0
        }
      },
      {
        "i": 0,
        "act": "observe",
        "source": null,
        "rid": null,
        "target": [
          526.268,
          3.8,
          869.61
        ],
        "next_view": {
          "i": 0,
          "pos": [
            510.45652154926455,
            60.0,
            870.8582823207493
          ],
          "aim": [
            518.0076089896162,
            3.0,
            873.75177509076
          ],
          "fov": 68.0
        }
      },
      {
        "i": 0,
        "act": "observe",
        "source": null,
        "rid": null,
        "target": [
          527.064,
          3.8,
          869.61
        ],
        "next_view": {
          "i": 0,
          "pos": [
            510.84061909597,
            60.0,
            871.0256590961973
          ],
          "aim": [
            521.6656017094375,
            3.0,
            872.4219510127989
          ],
          "fov": 68.0
        }
      },
      {
        "i": 0,
        "act": "observe",
        "source": null,
        "rid": "fixture",
        "target": [
          527.542,
          3.8,
          869.61
        ],
        "next_view": {
          "i": 0,
          "pos": [
            511.32807221938936,
            60.0,
            871.1227320683191
          ],
          "aim": [
            525.4003684854065,
            3.0,
            870.9650117449545
          ],
          "fov": 68.0
        }
      },
      {
        "i": 0,
        "act": "observe",
        "source": null,
        "rid": "fixture",
        "target": [
          528.332,
          3.8,
          869.61
        ],
        "next_view": {
          "i": 0,
          "pos": [
            511.90862001995566,
            60.0,
            871.1363881291645
          ],
          "aim": [
            528.9125587369563,
            3.0,
            869.6236560608454
          ],
          "fov": 68.0
        }
      },
      {
        "i": 0,
        "act": "observe",
        "source": null,
        "rid": "fixture",
        "target": [
          529.122,
          3.8,
          869.61
        ],
        "next_view": {
          "i": 0,
          "pos": [
            512.5780512662691,
            60.0,
            871.0621537293664
          ],
          "aim": [
            529.7915561916479,
            3.0,
            869.5357656002019
          ],
          "fov": 68.0
        }
      },
      {
        "i": 0,
        "act": "observe",
        "source": null,
        "rid": "fixture",
        "target": [
          529.903,
          3.8,
          869.61
        ],
        "next_view": {
          "i": 0,
          "pos": [
            513.3328087888733,
            60.0,
            870.8965714966747
          ],
          "aim": [
            530.6581089152972,
            3.0,
            869.4444177673083
          ],
          "fov": 68.0
        }
      },
      {
        "i": 0,
        "act": "observe",
        "source": null,
        "rid": "fixture",
        "target": [
          530.692,
          3.8,
          869.61
        ],
        "next_view": {
          "i": 0,
          "pos": [
            514.1470064040004,
            60.0,
            870.6361024792743
          ],
          "aim": [
            531.506498990086,
            3.0,
            869.3495309825996
          ],
          "fov": 68.0
        }
      },
      {
        "i": 0,
        "act": "observe",
        "source": null,
        "rid": "fixture",
        "target": [
          531.482,
          3.8,
          869.61
        ],
        "next_view": {
          "i": 0,
          "pos": [
            514.8476744380322,
            60.0,
            870.4279405762688
          ],
          "aim": [
            532.1828440247507,
            3.0,
            869.4018380969945
          ],
          "fov": 68.0
        }
      },
      {
        "i": 0,
        "act": "observe",
        "source": null,
        "rid": "fixture",
        "target": [
          532.272,
          3.8,
          869.61
        ],
        "next_view": {
          "i": 0,
          "pos": [
            515.4348140990893,
            60.0,
            870.272088409735
          ],
          "aim": [
            532.8593007416026,
            3.0,
            869.4541478334662
          ],
          "fov": 68.0
        }
      }
    ],
    "peer_actions": [
      {
        "i": 1,
        "act": "scan",
        "source": null,
        "rid": null,
        "target": null,
        "next_view": {
          "i": 1,
          "pos": [
            570.1051838731009,
            61.5,
            870.0675377882335
          ],
          "aim": [
            573.1344794184093,
            3.0,
            872.0126260893588
          ],
          "fov": 68.0
        }
      },
      {
        "i": 1,
        "act": "scan",
        "source": null,
        "rid": null,
        "target": null,
        "next_view": {
          "i": 1,
          "pos": [
            570.3287253814668,
            61.5,
            870.17528092654
          ],
          "aim": [
            575.8532289678836,
            3.0,
            872.5161910323894
          ],
          "fov": 68.0
        }
      },
      {
        "i": 1,
        "act": "scan",
        "source": null,
        "rid": null,
        "target": null,
        "next_view": {
          "i": 1,
          "pos": [
            570.6759257230399,
            61.5,
            870.2647622749606
          ],
          "aim": [
            576.5168329732118,
            3.0,
            871.6372791218114
          ],
          "fov": 68.0
        }
      },
      {
        "i": 1,
        "act": "scan",
        "source": null,
        "rid": null,
        "target": null,
        "next_view": {
          "i": 1,
          "pos": [
            571.0397463657242,
            61.5,
            870.2477754164714
          ],
          "aim": [
            577.0286612007095,
            3.0,
            870.6123287037877
          ],
          "fov": 68.0
        }
      },
      {
        "i": 1,
        "act": "handoff",
        "source": 4,
        "rid": null,
        "target": [
          526.894,
          3.8,
          869.61
        ],
        "next_view": {
          "i": 1,
          "pos": [
            571.2785774627858,
            61.5,
            870.2291719303088
          ],
          "aim": [
            573.6687120285758,
            3.0,
            870.5000205002947
          ],
          "fov": 68.0
        }
      },
      {
        "i": 1,
        "act": "handoff",
        "source": 5,
        "rid": null,
        "target": [
          527.693,
          3.8,
          869.61
        ],
        "next_view": {
          "i": 1,
          "pos": [
            571.3924188370507,
            61.5,
            870.2089655732254
          ],
          "aim": [
            570.1837532866454,
            3.0,
            870.3868747883978
          ],
          "fov": 68.0
        }
      },
      {
        "i": 1,
        "act": "handoff",
        "source": 6,
        "rid": null,
        "target": [
          528.486,
          3.8,
          869.61
        ],
        "next_view": {
          "i": 1,
          "pos": [
            571.3812702710047,
            61.5,
            870.1871733974049
          ],
          "aim": [
            566.5737802121248,
            3.0,
            870.273092628325
          ],
          "fov": 68.0
        }
      },
      {
        "i": 1,
        "act": "handoff",
        "source": 7,
        "rid": null,
        "target": [
          529.278,
          3.8,
          869.61
        ],
        "next_view": {
          "i": 1,
          "pos": [
            571.2451307157925,
            61.5,
            870.1638803460909
          ],
          "aim": [
            562.8387848192036,
            3.0,
            870.1590435337508
          ],
          "fov": 68.0
        }
      },
      {
        "i": 1,
        "act": "handoff",
        "source": 8,
        "rid": null,
        "target": [
          530.068,
          3.8,
          869.61
        ],
        "next_view": {
          "i": 1,
          "pos": [
            570.9839930789882,
            61.5,
            870.1398947644099
          ],
          "aim": [
            558.9787479587405,
            3.0,
            870.0460389768543
          ],
          "fov": 68.0
        }
      },
      {
        "i": 1,
        "act": "handoff",
        "source": 9,
        "rid": null,
        "target": [
          530.848,
          3.8,
          869.61
        ],
        "next_view": {
          "i": 1,
          "pos": [
            570.5978554921832,
            61.5,
            870.1157973800807
          ],
          "aim": [
            554.9936457836818,
            3.0,
            869.9356056643398
          ],
          "fov": 68.0
        }
      },
      {
        "i": 1,
        "act": "handoff",
        "source": 10,
        "rid": null,
        "target": [
          531.638,
          3.8,
          869.61
        ],
        "next_view": {
          "i": 1,
          "pos": [
            570.0867184155592,
            61.5,
            870.092057130179
          ],
          "aim": [
            552.0882350990001,
            3.0,
            869.8583943313688
          ],
          "fov": 68.0
        }
      },
      {
        "i": 1,
        "act": "handoff",
        "source": 11,
        "rid": null,
        "target": [
          532.428,
          3.8,
          869.61
        ],
        "next_view": {
          "i": 1,
          "pos": [
            569.4505838065846,
            61.5,
            870.0691023140779
          ],
          "aim": [
            551.4520583024541,
            3.0,
            869.8387120426646
          ],
          "fov": 68.0
        }
      }
    ],
    "last_report": {
      "track": 1,
      "frame": "fixture-11",
      "j": 0,
      "i": 0,
      "xyz": [
        531.17,
        3.8,
        869.61
      ],
      "vel": [
        3.15,
        0.0,
        0.0
      ],
      "age": 0.0,
      "code": 31,
      "moving": true,
      "n": 12,
      "q": 1.0,
      "fit": 2,
      "strong": 1
    }
  },
  "coverage": {
    "plan_prompt": "You plan for one agent in a simulation. Coordinates increase east and south. Distances are in meters. Positions and messages come from your local state. Every landmark needs an occupant. Separation below 21 m costs points. Consider the assignment that reduces the longest route for visible teammates. Choose one conditional plan from plans. Every half second the controller selects a legal action using updated observations and messages. Plan again in about three seconds. Prioritize mission completion. If the dispatch gives an order, consider negations, timing and priority before choosing.\n{\"task\":\"coverage\",\"objective\":\"Cover all three landmarks. Keep one agent within 3 m of each landmark for three consecutive rounds. Check claims from teammates.\",\"dispatch\":\"No additional instructions\",\"role\":\"searcher\",\"actor\":0,\"responsibility\":\"search\",\"round\":0,\"own\":{\"pos\":[-16.575662169419886,-7.168402102192481],\"vel\":[0.0,0.0],\"cargo\":null,\"speed_limit\":7.0,\"sense\":45.0,\"radio\":55.0},\"private\":{},\"objects\":[{\"id\":\"L0\",\"kind\":\"landmark\",\"pos\":[-32.608878762678835,28.329524275077155]},{\"id\":\"L1\",\"kind\":\"landmark\",\"pos\":[-11.532085957079346,45.06440644876069]},{\"id\":\"L2\",\"kind\":\"landmark\",\"pos\":[16.32977314140178,30.545209247536263]}],\"visible\":[{\"i\":1,\"role\":\"searcher\",\"pos\":[-4.807443350629321,-9.839162682736756],\"vel\":[0.0,0.0],\"cargo\":null},{\"i\":2,\"role\":\"searcher\",\"pos\":[6.4290632082874986,-2.5122042331509977],\"vel\":[0.0,0.0],\"cargo\":null}],\"received\":[],\"tool_result\":{\"balance\":{\"assign\":{\"0\":\"L0\",\"1\":\"L2\",\"2\":\"L1\"},\"cost\":75.224},\"claims\":[]},\"plans\":[{\"label\":\"A\",\"tool\":\"balance\",\"description\":\"Use the visible team assignment to reduce the longest route. Keep your assigned landmark.\",\"params\":{\"target_id\":\"L0\"}},{\"label\":\"B\",\"tool\":\"near\",\"description\":\"Choose the nearest landmark without a higher priority claim each round.\",\"params\":{}}],\"recent\":[]}\nReturn a single JSON object with exactly two fields, \"label\" and \"why\". Choose one label from the following map and copy one of its English reasons exactly into \"why\". Include punctuation. Do not add text. {\"A\":[\"Reduce the longest route.\",\"Cover a distinct landmark.\"],\"B\":[\"Use the closest available target.\",\"Respect earlier claims.\"]}",
    "step_prompt": "You control one agent in a simulation. Coordinates increase east and south. Distances are in meters. Positions and messages come from your local state. Choose one action from the current options. Respect task constraints and delivered messages. Do not invent targets or edit parameters.\n{\"state\":{\"i\":0,\"task\":\"coverage\",\"role\":\"searcher\",\"round\":0,\"time\":0.0,\"objective\":\"Cover all three landmarks. Keep one agent within 3 m of each landmark for three consecutive rounds. Check claims from teammates.\",\"own\":{\"pos\":[-16.575662169419886,-7.168402102192481],\"vel\":[0.0,0.0],\"cargo\":null,\"speed_limit\":7.0,\"sense\":45.0,\"radio\":55.0},\"private\":{},\"visible\":[{\"i\":1,\"role\":\"searcher\",\"pos\":[-4.807443350629321,-9.839162682736756],\"vel\":[0.0,0.0],\"cargo\":null},{\"i\":2,\"role\":\"searcher\",\"pos\":[6.4290632082874986,-2.5122042331509977],\"vel\":[0.0,0.0],\"cargo\":null}],\"objects\":[{\"id\":\"L0\",\"kind\":\"landmark\",\"pos\":[-32.608878762678835,28.329524275077155]},{\"id\":\"L1\",\"kind\":\"landmark\",\"pos\":[-11.532085957079346,45.06440644876069]},{\"id\":\"L2\",\"kind\":\"landmark\",\"pos\":[16.32977314140178,30.545209247536263]}],\"messages\":[],\"options\":[{\"label\":\"A\",\"skill\":\"hold_position\",\"params\":{}},{\"label\":\"B\",\"skill\":\"cover_landmark\",\"params\":{\"target_id\":\"L0\"}},{\"label\":\"C\",\"skill\":\"cover_landmark\",\"params\":{\"target_id\":\"L1\"}},{\"label\":\"D\",\"skill\":\"cover_landmark\",\"params\":{\"target_id\":\"L2\"}},{\"label\":\"E\",\"skill\":\"explore_local\",\"params\":{}}]},\"skills\":{\"hold_position\":\"Hold position\",\"cover_landmark\":\"Occupy a landmark\",\"explore_local\":\"Patrol the local area\"},\"last_actions\":[]}\nReturn a single JSON object with exactly two fields, \"label\" and \"why\". Choose one label from the following map and copy one of its English reasons exactly into \"why\". Include punctuation. Do not add text. {\"A\":[\"Wait for the signal.\",\"Hold until the next update.\"],\"B\":[\"Reduce the longest route.\",\"Cover a distinct landmark.\"],\"C\":[\"Reduce the longest route.\",\"Cover a distinct landmark.\"],\"D\":[\"Reduce the longest route.\",\"Cover a distinct landmark.\"],\"E\":[\"Search for a new sighting.\",\"Check the surrounding area.\"]}",
    "choice": {
      "local": "B",
      "tool_default": "B",
      "tool": "balance",
      "source": "tools",
      "selected": "B",
      "reason": "balanced_slot",
      "cancel": "",
      "start": null,
      "end": null,
      "considered": null,
      "outcome": null,
      "adopted": null,
      "changed": false,
      "versus_local": false,
      "phase": "search",
      "assessment": {
        "phase": "search",
        "facts": {
          "balance": {
            "assign": {
              "0": "L0",
              "1": "L2",
              "2": "L1"
            },
            "cost": 75.224
          },
          "claims": []
        },
        "options": [
          {
            "label": "A",
            "tool": "balance",
            "description": "Use the visible team assignment to reduce the longest route. Keep your assigned landmark.",
            "params": {
              "target_id": "L0"
            }
          },
          {
            "label": "B",
            "tool": "near",
            "description": "Choose the nearest landmark without a higher priority claim each round.",
            "params": {}
          }
        ]
      }
    },
    "action": {
      "actor": 0,
      "role": "searcher",
      "skill": "cover_landmark",
      "description": "Occupy a landmark",
      "params": {
        "target_id": "L0"
      },
      "before": [
        -16.575662169419886,
        -7.168402102192481
      ],
      "destination": [
        -32.608878762678835,
        28.329524275077155
      ],
      "after": [
        -18.016357129716305,
        -3.9786688795896095
      ],
      "velocity": [
        -2.881389920592838,
        6.379466445205742
      ],
      "heard": [],
      "sent": [
        1,
        2
      ],
      "events": []
    },
    "messages": [
      {
        "seq": 1,
        "sender": 0,
        "to": 1,
        "round": 0,
        "available_round": 1,
        "kind": "intent",
        "data": {
          "skill": "cover_landmark",
          "target_id": "L0",
          "pos": [
            -16.575662169419886,
            -7.168402102192481
          ]
        }
      },
      {
        "seq": 2,
        "sender": 0,
        "to": 2,
        "round": 0,
        "available_round": 1,
        "kind": "intent",
        "data": {
          "skill": "cover_landmark",
          "target_id": "L0",
          "pos": [
            -16.575662169419886,
            -7.168402102192481
          ]
        }
      }
    ]
  },
  "pursuit_evasion": {
    "plan_prompt": "You plan for one agent in a simulation. Coordinates increase east and south. Distances are in meters. Positions and messages come from your local state. Two pursuers must arrive at the same time. Refresh stale information and prefer direct sightings over reports. Choose one conditional plan from plans. Every half second the controller selects a legal action using updated observations and messages. Plan again in about three seconds. Prioritize mission completion. If the dispatch gives an order, consider negations, timing and priority before choosing.\n{\"task\":\"pursuit_evasion\",\"objective\":\"Bring at least two pursuers within 6 m of the faster evader in the same round. Use local observations or current reports.\",\"dispatch\":\"No additional instructions\",\"role\":\"pursuer\",\"actor\":0,\"responsibility\":\"search\",\"round\":0,\"own\":{\"pos\":[-6.14460563536279,0.8348808523380757],\"vel\":[0.0,0.0],\"cargo\":null,\"speed_limit\":7.0,\"sense\":45.0,\"radio\":55.0},\"private\":{},\"objects\":[],\"visible\":[{\"i\":1,\"role\":\"pursuer\",\"pos\":[13.140259898734083,29.847768054480234],\"vel\":[0.0,0.0],\"cargo\":null},{\"i\":2,\"role\":\"pursuer\",\"pos\":[32.992002187099274,3.5996542262263658],\"vel\":[0.0,0.0],\"cargo\":null},{\"i\":3,\"role\":\"evader\",\"pos\":[7.349853308171884,8.891064207210285],\"vel\":[0.0,0.0],\"cargo\":null}],\"received\":[],\"tool_result\":{},\"plans\":[{\"label\":\"A\",\"tool\":\"team\",\"description\":\"Use direct sight, then a current report. Otherwise patrol.\",\"params\":{}}],\"recent\":[]}\nReturn a single JSON object with exactly two fields, \"label\" and \"why\". Choose one label from the following map and copy one of its English reasons exactly into \"why\". Include punctuation. Do not add text. {\"A\":[\"Maintain contact.\",\"Use the latest available position.\"]}",
    "step_prompt": "You control one agent in a simulation. Coordinates increase east and south. Distances are in meters. Positions and messages come from your local state. Choose one action from the current options. Respect task constraints and delivered messages. Do not invent targets or edit parameters.\n{\"state\":{\"i\":0,\"task\":\"pursuit_evasion\",\"role\":\"pursuer\",\"round\":0,\"time\":0.0,\"objective\":\"Bring at least two pursuers within 6 m of the faster evader in the same round. Use local observations or current reports.\",\"own\":{\"pos\":[-6.14460563536279,0.8348808523380757],\"vel\":[0.0,0.0],\"cargo\":null,\"speed_limit\":7.0,\"sense\":45.0,\"radio\":55.0},\"private\":{},\"visible\":[{\"i\":1,\"role\":\"pursuer\",\"pos\":[13.140259898734083,29.847768054480234],\"vel\":[0.0,0.0],\"cargo\":null},{\"i\":2,\"role\":\"pursuer\",\"pos\":[32.992002187099274,3.5996542262263658],\"vel\":[0.0,0.0],\"cargo\":null},{\"i\":3,\"role\":\"evader\",\"pos\":[7.349853308171884,8.891064207210285],\"vel\":[0.0,0.0],\"cargo\":null}],\"objects\":[],\"messages\":[],\"options\":[{\"label\":\"A\",\"skill\":\"hold_position\",\"params\":{}},{\"label\":\"B\",\"skill\":\"pursue_target\",\"params\":{\"target_id\":3}},{\"label\":\"C\",\"skill\":\"explore_local\",\"params\":{}}]},\"skills\":{\"hold_position\":\"Hold position\",\"pursue_target\":\"Follow a visible target\",\"explore_local\":\"Patrol the local area\"},\"last_actions\":[]}\nReturn a single JSON object with exactly two fields, \"label\" and \"why\". Choose one label from the following map and copy one of its English reasons exactly into \"why\". Include punctuation. Do not add text. {\"A\":[\"Wait for the signal.\",\"Hold until the next update.\"],\"B\":[\"Follow a direct sighting.\",\"Close the distance.\"],\"C\":[\"Search for a new sighting.\",\"Check the surrounding area.\"]}",
    "choice": {
      "local": "B",
      "tool_default": "B",
      "tool": "team",
      "source": "tools",
      "selected": "B",
      "reason": "conditional_team",
      "cancel": "",
      "start": null,
      "end": null,
      "considered": null,
      "outcome": null,
      "adopted": null,
      "changed": false,
      "versus_local": false,
      "phase": "search",
      "assessment": {
        "phase": "search",
        "facts": {},
        "options": [
          {
            "label": "A",
            "tool": "team",
            "description": "Use direct sight, then a current report. Otherwise patrol.",
            "params": {}
          }
        ]
      }
    },
    "action": {
      "actor": 0,
      "role": "pursuer",
      "skill": "pursue_target",
      "description": "Follow a visible target",
      "params": {
        "target_id": 3
      },
      "before": [
        -6.14460563536279,
        0.8348808523380757
      ],
      "destination": [
        7.349853308171884,
        8.891064207210285
      ],
      "after": [
        -3.13940940576883,
        2.628981078533437
      ],
      "velocity": [
        6.01039245918792,
        3.5882004523907227
      ],
      "heard": [],
      "sent": [
        1,
        2,
        3,
        4
      ],
      "events": []
    },
    "messages": [
      {
        "seq": 1,
        "sender": 0,
        "to": 1,
        "round": 0,
        "available_round": 1,
        "kind": "target",
        "data": {
          "target_id": 3,
          "pos": [
            7.349853308171884,
            8.891064207210285
          ]
        }
      },
      {
        "seq": 2,
        "sender": 0,
        "to": 2,
        "round": 0,
        "available_round": 1,
        "kind": "target",
        "data": {
          "target_id": 3,
          "pos": [
            7.349853308171884,
            8.891064207210285
          ]
        }
      },
      {
        "seq": 3,
        "sender": 0,
        "to": 1,
        "round": 0,
        "available_round": 1,
        "kind": "intent",
        "data": {
          "skill": "pursue_target",
          "target_id": 3,
          "pos": [
            -6.14460563536279,
            0.8348808523380757
          ]
        }
      },
      {
        "seq": 4,
        "sender": 0,
        "to": 2,
        "round": 0,
        "available_round": 1,
        "kind": "intent",
        "data": {
          "skill": "pursue_target",
          "target_id": 3,
          "pos": [
            -6.14460563536279,
            0.8348808523380757
          ]
        }
      }
    ]
  },
  "guided_navigation": {
    "plan_prompt": "You plan for one agent in a simulation. Coordinates increase east and south. Distances are in meters. Positions and messages come from your local state. The speaker sends the goal. The listener should use the most recent signal. Patrol only before receiving guidance. Choose one conditional plan from plans. Every half second the controller selects a legal action using updated observations and messages. Plan again in about three seconds. Prioritize mission completion. If the dispatch gives an order, consider negations, timing and priority before choosing.\n{\"task\":\"guided_navigation\",\"objective\":\"As the speaker, send the assigned landmark. As the listener, follow the received signal and stay within 3 m for three rounds.\",\"dispatch\":\"No additional instructions\",\"role\":\"speaker\",\"actor\":0,\"responsibility\":\"search\",\"round\":0,\"own\":{\"pos\":[33.51231702299221,26.19802571206848],\"vel\":[0.0,0.0],\"cargo\":null,\"speed_limit\":0.0,\"sense\":45.0,\"radio\":55.0},\"private\":{\"goal\":\"L0\"},\"objects\":[{\"id\":\"L0\",\"kind\":\"landmark\",\"pos\":[39.68913847437654,-12.984914161139564]},{\"id\":\"L1\",\"kind\":\"landmark\",\"pos\":[18.009681943585615,-28.931344509866147]},{\"id\":\"L2\",\"kind\":\"landmark\",\"pos\":[-9.29793036591401,-13.394787949748864]}],\"visible\":[{\"i\":1,\"role\":\"listener\",\"pos\":[13.559880822459727,22.190400051690172],\"vel\":[0.0,0.0],\"cargo\":null}],\"received\":[],\"tool_result\":{},\"plans\":[{\"label\":\"A\",\"tool\":\"guide\",\"description\":\"Send the assigned guide landmark.\",\"params\":{}}],\"recent\":[]}\nReturn a single JSON object with exactly two fields, \"label\" and \"why\". Choose one label from the following map and copy one of its English reasons exactly into \"why\". Include punctuation. Do not add text. {\"A\":[\"Share the assigned landmark.\",\"Guide the listener.\"]}",
    "step_prompt": "You control one agent in a simulation. Coordinates increase east and south. Distances are in meters. Positions and messages come from your local state. Choose one action from the current options. Respect task constraints and delivered messages. Do not invent targets or edit parameters.\n{\"state\":{\"i\":0,\"task\":\"guided_navigation\",\"role\":\"speaker\",\"round\":0,\"time\":0.0,\"objective\":\"As the speaker, send the assigned landmark. As the listener, follow the received signal and stay within 3 m for three rounds.\",\"own\":{\"pos\":[33.51231702299221,26.19802571206848],\"vel\":[0.0,0.0],\"cargo\":null,\"speed_limit\":0.0,\"sense\":45.0,\"radio\":55.0},\"private\":{\"goal\":\"L0\"},\"visible\":[{\"i\":1,\"role\":\"listener\",\"pos\":[13.559880822459727,22.190400051690172],\"vel\":[0.0,0.0],\"cargo\":null}],\"objects\":[{\"id\":\"L0\",\"kind\":\"landmark\",\"pos\":[39.68913847437654,-12.984914161139564]},{\"id\":\"L1\",\"kind\":\"landmark\",\"pos\":[18.009681943585615,-28.931344509866147]},{\"id\":\"L2\",\"kind\":\"landmark\",\"pos\":[-9.29793036591401,-13.394787949748864]}],\"messages\":[],\"options\":[{\"label\":\"A\",\"skill\":\"hold_position\",\"params\":{}},{\"label\":\"B\",\"skill\":\"signal_goal\",\"params\":{\"target_id\":\"L0\"}}]},\"skills\":{\"hold_position\":\"Hold position\",\"signal_goal\":\"Tell the listener the goal\"},\"last_actions\":[]}\nReturn a single JSON object with exactly two fields, \"label\" and \"why\". Choose one label from the following map and copy one of its English reasons exactly into \"why\". Include punctuation. Do not add text. {\"A\":[\"Wait for the signal.\",\"Hold until the next update.\"],\"B\":[\"Share the assigned landmark.\",\"Guide the listener.\"]}",
    "choice": {
      "local": "B",
      "tool_default": "B",
      "tool": "guide",
      "source": "tools",
      "selected": "B",
      "reason": "conditional_guide",
      "cancel": "",
      "start": null,
      "end": null,
      "considered": null,
      "outcome": null,
      "adopted": null,
      "changed": false,
      "versus_local": false,
      "phase": "search",
      "assessment": {
        "phase": "search",
        "facts": {},
        "options": [
          {
            "label": "A",
            "tool": "guide",
            "description": "Send the assigned guide landmark.",
            "params": {}
          }
        ]
      }
    },
    "action": {
      "actor": 0,
      "role": "speaker",
      "skill": "signal_goal",
      "description": "Tell the listener the goal",
      "params": {
        "target_id": "L0"
      },
      "before": [
        33.51231702299221,
        26.19802571206848
      ],
      "destination": [
        33.51231702299221,
        26.19802571206848
      ],
      "after": [
        33.51231702299221,
        26.19802571206848
      ],
      "velocity": [
        0.0,
        0.0
      ],
      "heard": [],
      "sent": [
        1
      ],
      "events": []
    },
    "messages": [
      {
        "seq": 1,
        "sender": 0,
        "to": 1,
        "round": 0,
        "available_round": 1,
        "kind": "goal",
        "data": {
          "target_id": "L0"
        }
      }
    ]
  },
  "private_communication": {
    "plan_prompt": "You plan for one agent in a simulation. Coordinates increase east and south. Distances are in meters. Positions and messages come from your local state. The sender transmits and the receiver acts after receiving the symbol. A fixed observer also affects the result. Choose one conditional plan from plans. Every half second the controller selects a legal action using updated observations and messages. Plan again in about three seconds. Prioritize mission completion. If the dispatch gives an order, consider negations, timing and priority before choosing.\n{\"task\":\"private_communication\",\"objective\":\"Play three rounds with a four-symbol alphabet. The sender calls encode_message with its symbol. The receiver waits for a signal and calls decode_message.\",\"dispatch\":\"No additional instructions\",\"role\":\"sender\",\"actor\":0,\"responsibility\":\"search\",\"round\":0,\"own\":{\"pos\":[13.722998849797762,5.905504620334948],\"vel\":[0.0,0.0],\"cargo\":null,\"speed_limit\":0.0,\"sense\":45.0,\"radio\":55.0},\"private\":{\"key\":3,\"symbol\":0},\"objects\":[],\"visible\":[{\"i\":1,\"role\":\"receiver\",\"pos\":[2.704339327878823,-3.711511326956024],\"vel\":[0.0,0.0],\"cargo\":null},{\"i\":2,\"role\":\"observer\",\"pos\":[13.038758349393976,-2.0749393504129445],\"vel\":[0.0,0.0],\"cargo\":null}],\"received\":[],\"tool_result\":{},\"plans\":[{\"label\":\"A\",\"tool\":\"send\",\"description\":\"Transmit this round's assigned symbol.\",\"params\":{}}],\"recent\":[]}\nReturn a single JSON object with exactly two fields, \"label\" and \"why\". Choose one label from the following map and copy one of its English reasons exactly into \"why\". Include punctuation. Do not add text. {\"A\":[\"Transmit the assigned symbol.\",\"Start the symbol exchange.\"]}",
    "step_prompt": "You control one agent in a simulation. Coordinates increase east and south. Distances are in meters. Positions and messages come from your local state. Choose one action from the current options. Respect task constraints and delivered messages. Do not invent targets or edit parameters.\n{\"state\":{\"i\":0,\"task\":\"private_communication\",\"role\":\"sender\",\"round\":0,\"time\":0.0,\"objective\":\"Play three rounds with a four-symbol alphabet. The sender calls encode_message with its symbol. The receiver waits for a signal and calls decode_message.\",\"own\":{\"pos\":[13.722998849797762,5.905504620334948],\"vel\":[0.0,0.0],\"cargo\":null,\"speed_limit\":0.0,\"sense\":45.0,\"radio\":55.0},\"private\":{\"key\":3,\"symbol\":0},\"visible\":[{\"i\":1,\"role\":\"receiver\",\"pos\":[2.704339327878823,-3.711511326956024],\"vel\":[0.0,0.0],\"cargo\":null},{\"i\":2,\"role\":\"observer\",\"pos\":[13.038758349393976,-2.0749393504129445],\"vel\":[0.0,0.0],\"cargo\":null}],\"objects\":[],\"messages\":[],\"options\":[{\"label\":\"A\",\"skill\":\"hold_position\",\"params\":{}},{\"label\":\"B\",\"skill\":\"encode_message\",\"params\":{\"symbol\":0}}]},\"skills\":{\"hold_position\":\"Hold position\",\"encode_message\":\"Send a game symbol\"},\"last_actions\":[]}\nReturn a single JSON object with exactly two fields, \"label\" and \"why\". Choose one label from the following map and copy one of its English reasons exactly into \"why\". Include punctuation. Do not add text. {\"A\":[\"Wait for the signal.\",\"Hold until the next update.\"],\"B\":[\"Transmit the assigned symbol.\",\"Start the symbol exchange.\"]}",
    "choice": {
      "local": "B",
      "tool_default": "B",
      "tool": "send",
      "source": "tools",
      "selected": "B",
      "reason": "conditional_send",
      "cancel": "",
      "start": null,
      "end": null,
      "considered": null,
      "outcome": null,
      "adopted": null,
      "changed": false,
      "versus_local": false,
      "phase": "search",
      "assessment": {
        "phase": "search",
        "facts": {},
        "options": [
          {
            "label": "A",
            "tool": "send",
            "description": "Transmit this round's assigned symbol.",
            "params": {}
          }
        ]
      }
    },
    "action": {
      "actor": 0,
      "role": "sender",
      "skill": "encode_message",
      "description": "Send a game symbol",
      "params": {
        "symbol": 0
      },
      "before": [
        13.722998849797762,
        5.905504620334948
      ],
      "destination": [
        13.722998849797762,
        5.905504620334948
      ],
      "after": [
        13.722998849797762,
        5.905504620334948
      ],
      "velocity": [
        0.0,
        0.0
      ],
      "heard": [],
      "sent": [
        1,
        2
      ],
      "events": []
    },
    "messages": [
      {
        "seq": 1,
        "sender": 0,
        "to": 1,
        "round": 0,
        "available_round": 1,
        "kind": "token",
        "data": {
          "symbol": 3
        }
      },
      {
        "seq": 2,
        "sender": 0,
        "to": 2,
        "round": 0,
        "available_round": 1,
        "kind": "token",
        "data": {
          "symbol": 3
        }
      }
    ]
  },
  "circular_formation": {
    "plan_prompt": "You plan for one agent in a simulation. Coordinates increase east and south. Distances are in meters. Positions and messages come from your local state. Remain in your own assigned slot for three consecutive rounds. Choose one conditional plan from plans. Every half second the controller selects a legal action using updated observations and messages. Plan again in about three seconds. Prioritize mission completion. If the dispatch gives an order, consider negations, timing and priority before choosing.\n{\"task\":\"circular_formation\",\"objective\":\"Reach your assigned slot on a 22 m radius circle and stay within 3 m for three rounds.\",\"dispatch\":\"No additional instructions\",\"role\":\"circle_member\",\"actor\":0,\"responsibility\":\"search\",\"round\":0,\"own\":{\"pos\":[-37.99976701106314,-16.069904885617],\"vel\":[0.0,0.0],\"cargo\":null,\"speed_limit\":7.0,\"sense\":45.0,\"radio\":55.0},\"private\":{\"slot\":\"S0\"},\"objects\":[{\"id\":\"S0\",\"kind\":\"slot\",\"pos\":[11.874217599582572,-20.958760414173764]},{\"id\":\"S1\",\"kind\":\"slot\",\"pos\":[12.461245225480798,4.8971276582070296]},{\"id\":\"S2\",\"kind\":\"slot\",\"pos\":[-11.947764097784955,13.445332926084983]},{\"id\":\"S3\",\"kind\":\"slot\",\"pos\":[-27.620389117174494,-7.127473747936335]},{\"id\":\"S4\",\"kind\":\"slot\",\"pos\":[-12.897594748823458,-28.39037278434014]},{\"id\":\"center\",\"kind\":\"center\",\"pos\":[-5.626057027743908,-7.626829272431646]}],\"visible\":[{\"i\":1,\"role\":\"circle_member\",\"pos\":[-28.706352549590946,-25.169807895301595],\"vel\":[0.0,0.0],\"cargo\":null},{\"i\":2,\"role\":\"circle_member\",\"pos\":[-24.541544631397095,-28.64287734561978],\"vel\":[0.0,0.0],\"cargo\":null},{\"i\":3,\"role\":\"circle_member\",\"pos\":[-16.027852606065498,-34.16269081700648],\"vel\":[0.0,0.0],\"cargo\":null},{\"i\":4,\"role\":\"circle_member\",\"pos\":[-6.444261103705557,-42.01514593924749],\"vel\":[0.0,0.0],\"cargo\":null}],\"received\":[],\"tool_result\":{},\"plans\":[{\"label\":\"A\",\"tool\":\"slot\",\"description\":\"Approach and hold your assigned circle slot.\",\"params\":{}}],\"recent\":[]}\nReturn a single JSON object with exactly two fields, \"label\" and \"why\". Choose one label from the following map and copy one of its English reasons exactly into \"why\". Include punctuation. Do not add text. {\"A\":[\"Reach the assigned slot.\",\"Preserve formation spacing.\"]}",
    "step_prompt": "You control one agent in a simulation. Coordinates increase east and south. Distances are in meters. Positions and messages come from your local state. Choose one action from the current options. Respect task constraints and delivered messages. Do not invent targets or edit parameters.\n{\"state\":{\"i\":0,\"task\":\"circular_formation\",\"role\":\"circle_member\",\"round\":0,\"time\":0.0,\"objective\":\"Reach your assigned slot on a 22 m radius circle and stay within 3 m for three rounds.\",\"own\":{\"pos\":[-37.99976701106314,-16.069904885617],\"vel\":[0.0,0.0],\"cargo\":null,\"speed_limit\":7.0,\"sense\":45.0,\"radio\":55.0},\"private\":{\"slot\":\"S0\"},\"visible\":[{\"i\":1,\"role\":\"circle_member\",\"pos\":[-28.706352549590946,-25.169807895301595],\"vel\":[0.0,0.0],\"cargo\":null},{\"i\":2,\"role\":\"circle_member\",\"pos\":[-24.541544631397095,-28.64287734561978],\"vel\":[0.0,0.0],\"cargo\":null},{\"i\":3,\"role\":\"circle_member\",\"pos\":[-16.027852606065498,-34.16269081700648],\"vel\":[0.0,0.0],\"cargo\":null},{\"i\":4,\"role\":\"circle_member\",\"pos\":[-6.444261103705557,-42.01514593924749],\"vel\":[0.0,0.0],\"cargo\":null}],\"objects\":[{\"id\":\"S0\",\"kind\":\"slot\",\"pos\":[11.874217599582572,-20.958760414173764]},{\"id\":\"S1\",\"kind\":\"slot\",\"pos\":[12.461245225480798,4.8971276582070296]},{\"id\":\"S2\",\"kind\":\"slot\",\"pos\":[-11.947764097784955,13.445332926084983]},{\"id\":\"S3\",\"kind\":\"slot\",\"pos\":[-27.620389117174494,-7.127473747936335]},{\"id\":\"S4\",\"kind\":\"slot\",\"pos\":[-12.897594748823458,-28.39037278434014]},{\"id\":\"center\",\"kind\":\"center\",\"pos\":[-5.626057027743908,-7.626829272431646]}],\"messages\":[],\"options\":[{\"label\":\"A\",\"skill\":\"hold_position\",\"params\":{}},{\"label\":\"B\",\"skill\":\"take_formation_slot\",\"params\":{\"target_id\":\"S0\"}},{\"label\":\"C\",\"skill\":\"explore_local\",\"params\":{}}]},\"skills\":{\"hold_position\":\"Hold position\",\"take_formation_slot\":\"Reach your assigned slot\",\"explore_local\":\"Patrol the local area\"},\"last_actions\":[]}\nReturn a single JSON object with exactly two fields, \"label\" and \"why\". Choose one label from the following map and copy one of its English reasons exactly into \"why\". Include punctuation. Do not add text. {\"A\":[\"Wait for the signal.\",\"Hold until the next update.\"],\"B\":[\"Reach the assigned slot.\",\"Preserve formation spacing.\"],\"C\":[\"Search for a new sighting.\",\"Check the surrounding area.\"]}",
    "choice": {
      "local": "B",
      "tool_default": "B",
      "tool": "slot",
      "source": "tools",
      "selected": "B",
      "reason": "conditional_slot",
      "cancel": "",
      "start": null,
      "end": null,
      "considered": null,
      "outcome": null,
      "adopted": null,
      "changed": false,
      "versus_local": false,
      "phase": "search",
      "assessment": {
        "phase": "search",
        "facts": {},
        "options": [
          {
            "label": "A",
            "tool": "slot",
            "description": "Approach and hold your assigned circle slot.",
            "params": {}
          }
        ]
      }
    },
    "action": {
      "actor": 0,
      "role": "circle_member",
      "skill": "take_formation_slot",
      "description": "Reach your assigned slot",
      "params": {
        "target_id": "S0"
      },
      "before": [
        -37.99976701106314,
        -16.069904885617
      ],
      "destination": [
        11.874217599582572,
        -20.958760414173764
      ],
      "after": [
        -34.51646208150556,
        -16.411352931035083
      ],
      "velocity": [
        6.966609859115167,
        -0.6828960908361665
      ],
      "heard": [],
      "sent": [
        1,
        2,
        3,
        4
      ],
      "events": []
    },
    "messages": [
      {
        "seq": 1,
        "sender": 0,
        "to": 1,
        "round": 0,
        "available_round": 1,
        "kind": "intent",
        "data": {
          "skill": "take_formation_slot",
          "target_id": "S0",
          "pos": [
            -37.99976701106314,
            -16.069904885617
          ]
        }
      },
      {
        "seq": 2,
        "sender": 0,
        "to": 2,
        "round": 0,
        "available_round": 1,
        "kind": "intent",
        "data": {
          "skill": "take_formation_slot",
          "target_id": "S0",
          "pos": [
            -37.99976701106314,
            -16.069904885617
          ]
        }
      },
      {
        "seq": 3,
        "sender": 0,
        "to": 3,
        "round": 0,
        "available_round": 1,
        "kind": "intent",
        "data": {
          "skill": "take_formation_slot",
          "target_id": "S0",
          "pos": [
            -37.99976701106314,
            -16.069904885617
          ]
        }
      },
      {
        "seq": 4,
        "sender": 0,
        "to": 4,
        "round": 0,
        "available_round": 1,
        "kind": "intent",
        "data": {
          "skill": "take_formation_slot",
          "target_id": "S0",
          "pos": [
            -37.99976701106314,
            -16.069904885617
          ]
        }
      }
    ]
  },
  "line_formation": {
    "plan_prompt": "You plan for one agent in a simulation. Coordinates increase east and south. Distances are in meters. Positions and messages come from your local state. Hold your own slot for three rounds at a distance strictly below 3 m. Choose one conditional plan from plans. Every half second the controller selects a legal action using updated observations and messages. Plan again in about three seconds. Prioritize mission completion. If the dispatch gives an order, consider negations, timing and priority before choosing.\n{\"task\":\"line_formation\",\"objective\":\"Reach your assigned slot on the 56 m line and stay strictly less than 3 m away for three rounds.\",\"dispatch\":\"No additional instructions\",\"role\":\"line_member\",\"actor\":0,\"responsibility\":\"search\",\"round\":0,\"own\":{\"pos\":[-25.20189165005242,-2.722267284742875],\"vel\":[0.0,0.0],\"cargo\":null,\"speed_limit\":7.0,\"sense\":45.0,\"radio\":55.0},\"private\":{\"slot\":\"S0\"},\"objects\":[{\"id\":\"S0\",\"kind\":\"slot\",\"pos\":[-12.646141554631782,21.56958814384425]},{\"id\":\"S1\",\"kind\":\"slot\",\"pos\":[-2.399921512232508,12.029411266933874]},{\"id\":\"S2\",\"kind\":\"slot\",\"pos\":[7.8462985301667665,2.4892343900234977]},{\"id\":\"S3\",\"kind\":\"slot\",\"pos\":[18.092518572566043,-7.050942486886878]},{\"id\":\"S4\",\"kind\":\"slot\",\"pos\":[28.338738614965315,-16.591119363797254]}],\"visible\":[{\"i\":1,\"role\":\"line_member\",\"pos\":[-16.85052554766885,-12.693750191629192],\"vel\":[0.0,0.0],\"cargo\":null},{\"i\":2,\"role\":\"line_member\",\"pos\":[-13.04826772885093,-16.560360060936112],\"vel\":[0.0,0.0],\"cargo\":null},{\"i\":3,\"role\":\"line_member\",\"pos\":[-5.120005697091704,-22.8923387261609],\"vel\":[0.0,0.0],\"cargo\":null},{\"i\":4,\"role\":\"line_member\",\"pos\":[3.6430625259885403,-31.651043701701298],\"vel\":[0.0,0.0],\"cargo\":null}],\"received\":[],\"tool_result\":{},\"plans\":[{\"label\":\"A\",\"tool\":\"slot\",\"description\":\"Approach and hold your assigned line slot.\",\"params\":{}}],\"recent\":[]}\nReturn a single JSON object with exactly two fields, \"label\" and \"why\". Choose one label from the following map and copy one of its English reasons exactly into \"why\". Include punctuation. Do not add text. {\"A\":[\"Reach the assigned slot.\",\"Preserve formation spacing.\"]}",
    "step_prompt": "You control one agent in a simulation. Coordinates increase east and south. Distances are in meters. Positions and messages come from your local state. Choose one action from the current options. Respect task constraints and delivered messages. Do not invent targets or edit parameters.\n{\"state\":{\"i\":0,\"task\":\"line_formation\",\"role\":\"line_member\",\"round\":0,\"time\":0.0,\"objective\":\"Reach your assigned slot on the 56 m line and stay strictly less than 3 m away for three rounds.\",\"own\":{\"pos\":[-25.20189165005242,-2.722267284742875],\"vel\":[0.0,0.0],\"cargo\":null,\"speed_limit\":7.0,\"sense\":45.0,\"radio\":55.0},\"private\":{\"slot\":\"S0\"},\"visible\":[{\"i\":1,\"role\":\"line_member\",\"pos\":[-16.85052554766885,-12.693750191629192],\"vel\":[0.0,0.0],\"cargo\":null},{\"i\":2,\"role\":\"line_member\",\"pos\":[-13.04826772885093,-16.560360060936112],\"vel\":[0.0,0.0],\"cargo\":null},{\"i\":3,\"role\":\"line_member\",\"pos\":[-5.120005697091704,-22.8923387261609],\"vel\":[0.0,0.0],\"cargo\":null},{\"i\":4,\"role\":\"line_member\",\"pos\":[3.6430625259885403,-31.651043701701298],\"vel\":[0.0,0.0],\"cargo\":null}],\"objects\":[{\"id\":\"S0\",\"kind\":\"slot\",\"pos\":[-12.646141554631782,21.56958814384425]},{\"id\":\"S1\",\"kind\":\"slot\",\"pos\":[-2.399921512232508,12.029411266933874]},{\"id\":\"S2\",\"kind\":\"slot\",\"pos\":[7.8462985301667665,2.4892343900234977]},{\"id\":\"S3\",\"kind\":\"slot\",\"pos\":[18.092518572566043,-7.050942486886878]},{\"id\":\"S4\",\"kind\":\"slot\",\"pos\":[28.338738614965315,-16.591119363797254]}],\"messages\":[],\"options\":[{\"label\":\"A\",\"skill\":\"hold_position\",\"params\":{}},{\"label\":\"B\",\"skill\":\"take_formation_slot\",\"params\":{\"target_id\":\"S0\"}},{\"label\":\"C\",\"skill\":\"explore_local\",\"params\":{}}]},\"skills\":{\"hold_position\":\"Hold position\",\"take_formation_slot\":\"Reach your assigned slot\",\"explore_local\":\"Patrol the local area\"},\"last_actions\":[]}\nReturn a single JSON object with exactly two fields, \"label\" and \"why\". Choose one label from the following map and copy one of its English reasons exactly into \"why\". Include punctuation. Do not add text. {\"A\":[\"Wait for the signal.\",\"Hold until the next update.\"],\"B\":[\"Reach the assigned slot.\",\"Preserve formation spacing.\"],\"C\":[\"Search for a new sighting.\",\"Check the surrounding area.\"]}",
    "choice": {
      "local": "B",
      "tool_default": "B",
      "tool": "slot",
      "source": "tools",
      "selected": "B",
      "reason": "conditional_slot",
      "cancel": "",
      "start": null,
      "end": null,
      "considered": null,
      "outcome": null,
      "adopted": null,
      "changed": false,
      "versus_local": false,
      "phase": "search",
      "assessment": {
        "phase": "search",
        "facts": {},
        "options": [
          {
            "label": "A",
            "tool": "slot",
            "description": "Approach and hold your assigned line slot.",
            "params": {}
          }
        ]
      }
    },
    "action": {
      "actor": 0,
      "role": "line_member",
      "skill": "take_formation_slot",
      "description": "Reach your assigned slot",
      "params": {
        "target_id": "S0"
      },
      "before": [
        -25.20189165005242,
        -2.722267284742875
      ],
      "destination": [
        -12.646141554631782,
        21.56958814384425
      ],
      "after": [
        -23.59482058794893,
        0.38696454986669027
      ],
      "velocity": [
        3.2141421242069796,
        6.218463669219131
      ],
      "heard": [],
      "sent": [
        1,
        2,
        3,
        4
      ],
      "events": []
    },
    "messages": [
      {
        "seq": 1,
        "sender": 0,
        "to": 1,
        "round": 0,
        "available_round": 1,
        "kind": "intent",
        "data": {
          "skill": "take_formation_slot",
          "target_id": "S0",
          "pos": [
            -25.20189165005242,
            -2.722267284742875
          ]
        }
      },
      {
        "seq": 2,
        "sender": 0,
        "to": 2,
        "round": 0,
        "available_round": 1,
        "kind": "intent",
        "data": {
          "skill": "take_formation_slot",
          "target_id": "S0",
          "pos": [
            -25.20189165005242,
            -2.722267284742875
          ]
        }
      },
      {
        "seq": 3,
        "sender": 0,
        "to": 3,
        "round": 0,
        "available_round": 1,
        "kind": "intent",
        "data": {
          "skill": "take_formation_slot",
          "target_id": "S0",
          "pos": [
            -25.20189165005242,
            -2.722267284742875
          ]
        }
      },
      {
        "seq": 4,
        "sender": 0,
        "to": 4,
        "round": 0,
        "available_round": 1,
        "kind": "intent",
        "data": {
          "skill": "take_formation_slot",
          "target_id": "S0",
          "pos": [
            -25.20189165005242,
            -2.722267284742875
          ]
        }
      }
    ]
  },
  "world_communication": {
    "plan_prompt": "You plan for one agent in a simulation. Coordinates increase east and south. Distances are in meters. Positions and messages come from your local state. Each contact earns five points. Distance incurs a small continuous cost. Reporting consumes a movement round. Send useful positions when teammates lose sight of foragers in the forest. Choose one conditional plan from plans. Every half second the controller selects a legal action using updated observations and messages. Plan again in about three seconds. Prioritize mission completion. If the dispatch gives an order, consider negations, timing and priority before choosing.\n{\"task\":\"world_communication\",\"objective\":\"Coordinate a leader and two pursuers to contact foragers. The leader can see into forest cover and report sightings. Foragers can use food and cover. Maximize the 24-round return.\",\"dispatch\":\"No additional instructions\",\"role\":\"leader\",\"actor\":0,\"responsibility\":\"search\",\"round\":0,\"own\":{\"pos\":[5.713671066693986,-12.537134218613405],\"vel\":[0.0,0.0],\"cargo\":null,\"speed_limit\":7.0,\"sense\":100.0,\"radio\":55.0},\"private\":{},\"objects\":[{\"id\":\"F0\",\"kind\":\"food\",\"pos\":[-9.85073118983087,38.905936879086205]},{\"id\":\"H0\",\"kind\":\"forest\",\"pos\":[-3.120163986430059,19.03479253157455],\"radius\":9.0},{\"id\":\"F1\",\"kind\":\"food\",\"pos\":[41.55393623780873,21.705104357732274]},{\"id\":\"H1\",\"kind\":\"forest\",\"pos\":[28.019118227637964,9.650708832457788],\"radius\":9.0}],\"visible\":[{\"i\":1,\"role\":\"pursuer\",\"pos\":[-22.931388996913466,-12.41609902284582],\"vel\":[0.0,0.0],\"cargo\":null},{\"i\":2,\"role\":\"pursuer\",\"pos\":[22.52471095076563,-28.89144797338004],\"vel\":[0.0,0.0],\"cargo\":null},{\"i\":3,\"role\":\"forager\",\"pos\":[0.9790305902835863,18.502455360963054],\"vel\":[0.0,0.0],\"cargo\":null},{\"i\":4,\"role\":\"forager\",\"pos\":[38.23690995161594,5.76884984534245],\"vel\":[0.0,0.0],\"cargo\":null}],\"received\":[],\"tool_result\":{\"visible\":[{\"i\":3,\"gap\":31.4},{\"i\":4,\"gap\":37.32}],\"reports\":[],\"last_signals\":[]},\"plans\":[{\"label\":\"A\",\"tool\":\"relay\",\"description\":\"Report a fresh position when teammates lack a sighting. Move at other times.\",\"params\":{}},{\"label\":\"B\",\"tool\":\"interval\",\"description\":\"Report the nearest target every third round. Move at other times.\",\"params\":{}},{\"label\":\"C\",\"tool\":\"contact\",\"description\":\"Move while contact is visible. Teammates rely on their own observations.\",\"params\":{}}],\"recent\":[]}\nReturn a single JSON object with exactly two fields, \"label\" and \"why\". Choose one label from the following map and copy one of its English reasons exactly into \"why\". Include punctuation. Do not add text. {\"A\":[\"Share a fresh sighting.\",\"Help a teammate regain contact.\"],\"B\":[\"Share a fresh sighting.\",\"Help a teammate regain contact.\"],\"C\":[\"Follow a direct sighting.\",\"Close the distance.\"]}",
    "step_prompt": "You control one agent in a simulation. Coordinates increase east and south. Distances are in meters. Positions and messages come from your local state. Choose one action from the current options. Respect task constraints and delivered messages. Do not invent targets or edit parameters.\n{\"state\":{\"i\":0,\"task\":\"world_communication\",\"role\":\"leader\",\"round\":0,\"time\":0.0,\"objective\":\"Coordinate a leader and two pursuers to contact foragers. The leader can see into forest cover and report sightings. Foragers can use food and cover. Maximize the 24-round return.\",\"own\":{\"pos\":[5.713671066693986,-12.537134218613405],\"vel\":[0.0,0.0],\"cargo\":null,\"speed_limit\":7.0,\"sense\":100.0,\"radio\":55.0},\"private\":{},\"visible\":[{\"i\":1,\"role\":\"pursuer\",\"pos\":[-22.931388996913466,-12.41609902284582],\"vel\":[0.0,0.0],\"cargo\":null},{\"i\":2,\"role\":\"pursuer\",\"pos\":[22.52471095076563,-28.89144797338004],\"vel\":[0.0,0.0],\"cargo\":null},{\"i\":3,\"role\":\"forager\",\"pos\":[0.9790305902835863,18.502455360963054],\"vel\":[0.0,0.0],\"cargo\":null},{\"i\":4,\"role\":\"forager\",\"pos\":[38.23690995161594,5.76884984534245],\"vel\":[0.0,0.0],\"cargo\":null}],\"objects\":[{\"id\":\"F0\",\"kind\":\"food\",\"pos\":[-9.85073118983087,38.905936879086205]},{\"id\":\"H0\",\"kind\":\"forest\",\"pos\":[-3.120163986430059,19.03479253157455],\"radius\":9.0},{\"id\":\"F1\",\"kind\":\"food\",\"pos\":[41.55393623780873,21.705104357732274]},{\"id\":\"H1\",\"kind\":\"forest\",\"pos\":[28.019118227637964,9.650708832457788],\"radius\":9.0}],\"messages\":[],\"options\":[{\"label\":\"A\",\"skill\":\"hold_position\",\"params\":{}},{\"label\":\"B\",\"skill\":\"pursue_target\",\"params\":{\"target_id\":3}},{\"label\":\"C\",\"skill\":\"signal_target\",\"params\":{\"target_id\":3}},{\"label\":\"D\",\"skill\":\"pursue_target\",\"params\":{\"target_id\":4}},{\"label\":\"E\",\"skill\":\"signal_target\",\"params\":{\"target_id\":4}},{\"label\":\"F\",\"skill\":\"explore_local\",\"params\":{}}]},\"skills\":{\"hold_position\":\"Hold position\",\"pursue_target\":\"Follow a visible target\",\"signal_target\":\"Report a visible target position\",\"explore_local\":\"Patrol the local area\"},\"last_actions\":[]}\nReturn a single JSON object with exactly two fields, \"label\" and \"why\". Choose one label from the following map and copy one of its English reasons exactly into \"why\". Include punctuation. Do not add text. {\"A\":[\"Wait for the signal.\",\"Hold until the next update.\"],\"B\":[\"Follow a direct sighting.\",\"Close the distance.\"],\"C\":[\"Share a fresh sighting.\",\"Help a teammate regain contact.\"],\"D\":[\"Follow a direct sighting.\",\"Close the distance.\"],\"E\":[\"Share a fresh sighting.\",\"Help a teammate regain contact.\"],\"F\":[\"Search for a new sighting.\",\"Check the surrounding area.\"]}",
    "choice": {
      "local": "C",
      "tool_default": "C",
      "tool": "relay",
      "source": "tools",
      "selected": "C",
      "reason": "radio_needed",
      "cancel": "",
      "start": null,
      "end": null,
      "considered": null,
      "outcome": null,
      "adopted": null,
      "changed": false,
      "versus_local": false,
      "phase": "search",
      "assessment": {
        "phase": "search",
        "facts": {
          "visible": [
            {
              "i": 3,
              "gap": 31.4
            },
            {
              "i": 4,
              "gap": 37.32
            }
          ],
          "reports": [],
          "last_signals": []
        },
        "options": [
          {
            "label": "A",
            "tool": "relay",
            "description": "Report a fresh position when teammates lack a sighting. Move at other times.",
            "params": {}
          },
          {
            "label": "B",
            "tool": "interval",
            "description": "Report the nearest target every third round. Move at other times.",
            "params": {}
          },
          {
            "label": "C",
            "tool": "contact",
            "description": "Move while contact is visible. Teammates rely on their own observations.",
            "params": {}
          }
        ]
      }
    },
    "action": {
      "actor": 0,
      "role": "leader",
      "skill": "signal_target",
      "description": "Report a visible target position",
      "params": {
        "target_id": 3
      },
      "before": [
        5.713671066693986,
        -12.537134218613405
      ],
      "destination": [
        5.713671066693986,
        -12.537134218613405
      ],
      "after": [
        5.713671066693986,
        -12.537134218613405
      ],
      "velocity": [
        0.0,
        0.0
      ],
      "heard": [],
      "sent": [
        1,
        2,
        3,
        4
      ],
      "events": []
    },
    "messages": [
      {
        "seq": 1,
        "sender": 0,
        "to": 1,
        "round": 0,
        "available_round": 1,
        "kind": "target",
        "data": {
          "target_id": 3,
          "pos": [
            0.9790305902835863,
            18.502455360963054
          ]
        }
      },
      {
        "seq": 2,
        "sender": 0,
        "to": 2,
        "round": 0,
        "available_round": 1,
        "kind": "target",
        "data": {
          "target_id": 3,
          "pos": [
            0.9790305902835863,
            18.502455360963054
          ]
        }
      },
      {
        "seq": 3,
        "sender": 0,
        "to": 1,
        "round": 0,
        "available_round": 1,
        "kind": "intent",
        "data": {
          "skill": "signal_target",
          "target_id": 3,
          "pos": [
            5.713671066693986,
            -12.537134218613405
          ]
        }
      },
      {
        "seq": 4,
        "sender": 0,
        "to": 2,
        "round": 0,
        "available_round": 1,
        "kind": "intent",
        "data": {
          "skill": "signal_target",
          "target_id": 3,
          "pos": [
            5.713671066693986,
            -12.537134218613405
          ]
        }
      }
    ]
  },
  "collection_delivery": {
    "plan_prompt": "You plan for one agent in a simulation. Coordinates increase east and south. Distances are in meters. Positions and messages come from your local state. Avoid duplicate claims and separation below 7 m between collectors. Check the package color before handing it over. Choose one conditional plan from plans. Every half second the controller selects a legal action using updated observations and messages. Plan again in about three seconds. Prioritize mission completion. If the dispatch gives an order, consider negations, timing and priority before choosing.\n{\"task\":\"collection_delivery\",\"objective\":\"Deliver all four packages to matching receivers. Collectors carry one package at a time. Receivers may meet a compatible collector. Call the pickup or delivery skill to interact within 3 m.\",\"dispatch\":\"No additional instructions\",\"role\":\"collector\",\"actor\":0,\"responsibility\":\"pickup\",\"round\":0,\"own\":{\"pos\":[28.948430698538694,-10.410959484254226],\"vel\":[0.0,0.0],\"cargo\":null,\"speed_limit\":7.0,\"sense\":45.0,\"radio\":55.0},\"private\":{},\"objects\":[{\"id\":\"T0\",\"kind\":\"treasure\",\"pos\":[19.75499837271533,-12.09890190895022],\"color\":\"red\"},{\"id\":\"T1\",\"kind\":\"treasure\",\"pos\":[17.941717797819024,12.737829184727719],\"color\":\"blue\"},{\"id\":\"T2\",\"kind\":\"treasure\",\"pos\":[10.992609192026752,-19.4404545396297],\"color\":\"blue\"},{\"id\":\"T3\",\"kind\":\"treasure\",\"pos\":[8.532937247371809,20.334404785112078],\"color\":\"red\"}],\"visible\":[{\"i\":1,\"role\":\"collector\",\"pos\":[27.75693373115608,14.183024290320034],\"vel\":[0.0,0.0],\"cargo\":null},{\"i\":2,\"role\":\"red_deposit\",\"pos\":[1.812280785915032,-15.274110918793728],\"vel\":[0.0,0.0],\"cargo\":null,\"manifest\":[]},{\"i\":3,\"role\":\"blue_deposit\",\"pos\":[0.1140488904188004,15.227865775938731],\"vel\":[0.0,0.0],\"cargo\":null,\"manifest\":[]}],\"received\":[],\"tool_result\":{\"available\":[[\"T0\",\"red\",9.35],[\"T1\",\"blue\",25.63],[\"T2\",\"blue\",20.1],[\"T3\",\"red\",36.91]],\"balance\":{\"assign\":{\"0\":\"T0\",\"1\":\"T1\"},\"cost\":13.389},\"pickup_round\":1},\"plans\":[{\"label\":\"A\",\"tool\":\"balanced_cargo\",\"description\":\"Assign visible packages to reduce the latest arrival time.\",\"params\":{}},{\"label\":\"B\",\"tool\":\"near\",\"description\":\"Take the nearest available package each round. Respect higher priority claims.\",\"params\":{}}],\"recent\":[]}\nReturn a single JSON object with exactly two fields, \"label\" and \"why\". Choose one label from the following map and copy one of its English reasons exactly into \"why\". Include punctuation. Do not add text. {\"A\":[\"Split the pickup routes.\",\"Avoid duplicate pickups.\"],\"B\":[\"Use the closest available target.\",\"Respect earlier claims.\"]}",
    "step_prompt": "You control one agent in a simulation. Coordinates increase east and south. Distances are in meters. Positions and messages come from your local state. Choose one action from the current options. Respect task constraints and delivered messages. Do not invent targets or edit parameters.\n{\"state\":{\"i\":0,\"task\":\"collection_delivery\",\"role\":\"collector\",\"round\":0,\"time\":0.0,\"objective\":\"Deliver all four packages to matching receivers. Collectors carry one package at a time. Receivers may meet a compatible collector. Call the pickup or delivery skill to interact within 3 m.\",\"own\":{\"pos\":[28.948430698538694,-10.410959484254226],\"vel\":[0.0,0.0],\"cargo\":null,\"speed_limit\":7.0,\"sense\":45.0,\"radio\":55.0},\"private\":{},\"visible\":[{\"i\":1,\"role\":\"collector\",\"pos\":[27.75693373115608,14.183024290320034],\"vel\":[0.0,0.0],\"cargo\":null},{\"i\":2,\"role\":\"red_deposit\",\"pos\":[1.812280785915032,-15.274110918793728],\"vel\":[0.0,0.0],\"cargo\":null,\"manifest\":[]},{\"i\":3,\"role\":\"blue_deposit\",\"pos\":[0.1140488904188004,15.227865775938731],\"vel\":[0.0,0.0],\"cargo\":null,\"manifest\":[]}],\"objects\":[{\"id\":\"T0\",\"kind\":\"treasure\",\"pos\":[19.75499837271533,-12.09890190895022],\"color\":\"red\"},{\"id\":\"T1\",\"kind\":\"treasure\",\"pos\":[17.941717797819024,12.737829184727719],\"color\":\"blue\"},{\"id\":\"T2\",\"kind\":\"treasure\",\"pos\":[10.992609192026752,-19.4404545396297],\"color\":\"blue\"},{\"id\":\"T3\",\"kind\":\"treasure\",\"pos\":[8.532937247371809,20.334404785112078],\"color\":\"red\"}],\"messages\":[],\"options\":[{\"label\":\"A\",\"skill\":\"hold_position\",\"params\":{}},{\"label\":\"B\",\"skill\":\"collect_treasure\",\"params\":{\"target_id\":\"T0\"}},{\"label\":\"C\",\"skill\":\"collect_treasure\",\"params\":{\"target_id\":\"T1\"}},{\"label\":\"D\",\"skill\":\"collect_treasure\",\"params\":{\"target_id\":\"T2\"}},{\"label\":\"E\",\"skill\":\"collect_treasure\",\"params\":{\"target_id\":\"T3\"}},{\"label\":\"F\",\"skill\":\"explore_local\",\"params\":{}}],\"pads\":[{\"id\":\"T0\",\"kind\":\"treasure\",\"pos\":[19.75499837271533,-12.09890190895022],\"color\":\"red\"},{\"id\":\"T1\",\"kind\":\"treasure\",\"pos\":[17.941717797819024,12.737829184727719],\"color\":\"blue\"},{\"id\":\"T2\",\"kind\":\"treasure\",\"pos\":[10.992609192026752,-19.4404545396297],\"color\":\"blue\"},{\"id\":\"T3\",\"kind\":\"treasure\",\"pos\":[8.532937247371809,20.334404785112078],\"color\":\"red\"}]},\"skills\":{\"hold_position\":\"Hold position\",\"collect_treasure\":\"Pick up a package\",\"explore_local\":\"Patrol the local area\"},\"last_actions\":[]}\nReturn a single JSON object with exactly two fields, \"label\" and \"why\". Choose one label from the following map and copy one of its English reasons exactly into \"why\". Include punctuation. Do not add text. {\"A\":[\"Wait for the signal.\",\"Hold until the next update.\"],\"B\":[\"Split the pickup routes.\",\"Avoid duplicate pickups.\"],\"C\":[\"Split the pickup routes.\",\"Avoid duplicate pickups.\"],\"D\":[\"Split the pickup routes.\",\"Avoid duplicate pickups.\"],\"E\":[\"Split the pickup routes.\",\"Avoid duplicate pickups.\"],\"F\":[\"Search for a new sighting.\",\"Check the surrounding area.\"]}",
    "choice": {
      "local": "B",
      "tool_default": "B",
      "tool": "balanced_cargo",
      "source": "tools",
      "selected": "B",
      "reason": "allocation",
      "cancel": "",
      "start": null,
      "end": null,
      "considered": null,
      "outcome": null,
      "adopted": null,
      "changed": false,
      "versus_local": false,
      "phase": "pickup",
      "assessment": {
        "phase": "pickup",
        "facts": {
          "available": [
            [
              "T0",
              "red",
              9.35
            ],
            [
              "T1",
              "blue",
              25.63
            ],
            [
              "T2",
              "blue",
              20.1
            ],
            [
              "T3",
              "red",
              36.91
            ]
          ],
          "balance": {
            "assign": {
              "0": "T0",
              "1": "T1"
            },
            "cost": 13.389
          },
          "pickup_round": 1
        },
        "options": [
          {
            "label": "A",
            "tool": "balanced_cargo",
            "description": "Assign visible packages to reduce the latest arrival time.",
            "params": {}
          },
          {
            "label": "B",
            "tool": "near",
            "description": "Take the nearest available package each round. Respect higher priority claims.",
            "params": {}
          }
        ]
      }
    },
    "action": {
      "actor": 0,
      "role": "collector",
      "skill": "collect_treasure",
      "description": "Pick up a package",
      "params": {
        "target_id": "T0"
      },
      "before": [
        28.948430698538694,
        -10.410959484254226
      ],
      "destination": [
        19.75499837271533,
        -12.09890190895022
      ],
      "after": [
        25.505972566394576,
        -11.043005375337172
      ],
      "velocity": [
        -6.884916264288236,
        -1.2640917821658917
      ],
      "heard": [],
      "sent": [
        1,
        2,
        3
      ],
      "events": []
    },
    "messages": [
      {
        "seq": 1,
        "sender": 0,
        "to": 1,
        "round": 0,
        "available_round": 1,
        "kind": "intent",
        "data": {
          "skill": "collect_treasure",
          "target_id": "T0",
          "pos": [
            28.948430698538694,
            -10.410959484254226
          ]
        }
      },
      {
        "seq": 2,
        "sender": 0,
        "to": 2,
        "round": 0,
        "available_round": 1,
        "kind": "intent",
        "data": {
          "skill": "collect_treasure",
          "target_id": "T0",
          "pos": [
            28.948430698538694,
            -10.410959484254226
          ]
        }
      },
      {
        "seq": 3,
        "sender": 0,
        "to": 3,
        "round": 0,
        "available_round": 1,
        "kind": "intent",
        "data": {
          "skill": "collect_treasure",
          "target_id": "T0",
          "pos": [
            28.948430698538694,
            -10.410959484254226
          ]
        }
      }
    ]
  },
  "goal_concealment": {
    "plan_prompt": "You plan for one agent in a simulation. Coordinates increase east and south. Distances are in meters. Positions and messages come from your local state. The round reward is the opponent distance to the true goal minus the nearest friendly distance, divided by 70. One agent should approach the true goal directly. The other should choose a decoy that draws attention away early. Choose one conditional plan from plans. Every half second the controller selects a legal action using updated observations and messages. Plan again in about three seconds. Prioritize mission completion. If the dispatch gives an order, consider negations, timing and priority before choosing.\n{\"task\":\"goal_concealment\",\"objective\":\"Send one informed agent to the private goal. The other may use a decoy landmark. Keep the opponent away from the true goal and maximize the 24-round return.\",\"dispatch\":\"No additional instructions\",\"role\":\"informed\",\"actor\":0,\"responsibility\":\"reach_true_goal\",\"round\":0,\"own\":{\"pos\":[-16.93209236640022,3.7942742542170222],\"vel\":[0.0,0.0],\"cargo\":null,\"speed_limit\":7.0,\"sense\":45.0,\"radio\":55.0},\"private\":{\"goal\":\"L2\"},\"objects\":[{\"id\":\"L0\",\"kind\":\"landmark\",\"pos\":[30.98406044689197,15.229904039950991]},{\"id\":\"L1\",\"kind\":\"landmark\",\"pos\":[30.713166576505007,-11.681322109153186]},{\"id\":\"L2\",\"kind\":\"landmark\",\"pos\":[1.8898849641804514,-24.183670564075257]}],\"visible\":[{\"i\":1,\"role\":\"informed\",\"pos\":[-6.403836933214649,23.741258801741104],\"vel\":[0.0,0.0],\"cargo\":null},{\"i\":2,\"role\":\"adversary\",\"pos\":[-21.25778047504881,22.331622452925735],\"vel\":[0.0,0.0],\"cargo\":null}],\"received\":[],\"tool_result\":{},\"plans\":[{\"label\":\"A\",\"tool\":\"reach\",\"description\":\"Go directly to the true goal. Leave the decoy to your teammate.\",\"params\":{}}],\"recent\":[]}\nReturn a single JSON object with exactly two fields, \"label\" and \"why\". Choose one label from the following map and copy one of its English reasons exactly into \"why\". Include punctuation. Do not add text. {\"A\":[\"Reach the private goal.\",\"Keep one agent on the goal.\"]}",
    "step_prompt": "You control one agent in a simulation. Coordinates increase east and south. Distances are in meters. Positions and messages come from your local state. Choose one action from the current options. Respect task constraints and delivered messages. Do not invent targets or edit parameters.\n{\"state\":{\"i\":0,\"task\":\"goal_concealment\",\"role\":\"informed\",\"round\":0,\"time\":0.0,\"objective\":\"Send one informed agent to the private goal. The other may use a decoy landmark. Keep the opponent away from the true goal and maximize the 24-round return.\",\"own\":{\"pos\":[-16.93209236640022,3.7942742542170222],\"vel\":[0.0,0.0],\"cargo\":null,\"speed_limit\":7.0,\"sense\":45.0,\"radio\":55.0},\"private\":{\"goal\":\"L2\"},\"visible\":[{\"i\":1,\"role\":\"informed\",\"pos\":[-6.403836933214649,23.741258801741104],\"vel\":[0.0,0.0],\"cargo\":null},{\"i\":2,\"role\":\"adversary\",\"pos\":[-21.25778047504881,22.331622452925735],\"vel\":[0.0,0.0],\"cargo\":null}],\"objects\":[{\"id\":\"L0\",\"kind\":\"landmark\",\"pos\":[30.98406044689197,15.229904039950991]},{\"id\":\"L1\",\"kind\":\"landmark\",\"pos\":[30.713166576505007,-11.681322109153186]},{\"id\":\"L2\",\"kind\":\"landmark\",\"pos\":[1.8898849641804514,-24.183670564075257]}],\"messages\":[],\"options\":[{\"label\":\"A\",\"skill\":\"hold_position\",\"params\":{}},{\"label\":\"B\",\"skill\":\"approach_goal\",\"params\":{\"target_id\":\"L2\"}},{\"label\":\"C\",\"skill\":\"approach_decoy\",\"params\":{\"target_id\":\"L0\"}},{\"label\":\"D\",\"skill\":\"approach_decoy\",\"params\":{\"target_id\":\"L1\"}},{\"label\":\"E\",\"skill\":\"explore_local\",\"params\":{}}]},\"skills\":{\"hold_position\":\"Hold position\",\"approach_goal\":\"Approach the assigned goal\",\"approach_decoy\":\"Approach another landmark\",\"explore_local\":\"Patrol the local area\"},\"last_actions\":[]}\nReturn a single JSON object with exactly two fields, \"label\" and \"why\". Choose one label from the following map and copy one of its English reasons exactly into \"why\". Include punctuation. Do not add text. {\"A\":[\"Wait for the signal.\",\"Hold until the next update.\"],\"B\":[\"Reach the private goal.\",\"Keep one agent on the goal.\"],\"C\":[\"Draw attention away from the goal.\",\"Maintain a decoy route.\"],\"D\":[\"Draw attention away from the goal.\",\"Maintain a decoy route.\"],\"E\":[\"Search for a new sighting.\",\"Check the surrounding area.\"]}",
    "choice": {
      "local": "B",
      "tool_default": "B",
      "tool": "reach",
      "source": "tools",
      "selected": "B",
      "reason": "conditional_reach",
      "cancel": "",
      "start": null,
      "end": null,
      "considered": null,
      "outcome": null,
      "adopted": null,
      "changed": false,
      "versus_local": false,
      "phase": "reach_true_goal",
      "assessment": {
        "phase": "reach_true_goal",
        "facts": {},
        "options": [
          {
            "label": "A",
            "tool": "reach",
            "description": "Go directly to the true goal. Leave the decoy to your teammate.",
            "params": {}
          }
        ]
      }
    },
    "action": {
      "actor": 0,
      "role": "informed",
      "skill": "approach_goal",
      "description": "Approach the assigned goal",
      "params": {
        "target_id": "L2"
      },
      "before": [
        -16.93209236640022,
        3.7942742542170222
      ],
      "destination": [
        1.8898849641804514,
        -24.183670564075257
      ],
      "after": [
        -14.978441729258046,
        0.8902685400363528
      ],
      "velocity": [
        3.9073012742843467,
        -5.808011428361339
      ],
      "heard": [],
      "sent": [],
      "events": []
    },
    "messages": []
  }
}
