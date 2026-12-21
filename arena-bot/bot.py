"""My arena bot. Three decisions are open: TODO 1, 2 and 3.

The code around them runs, but it has bugs, like any first draft. Nothing here tells you where they are.
"""


def play(game, phase):
    """The arena calls this twice a day: first with phase "bids", then with phase "trading"."""
    if phase == "bids":
        bid_for_today(game)


def bid_for_today(game):
    market = game.see_market()
    status = game.my_status()
    today = market["round"] - 1                       # needs count the days from 0 (Sunday)
    needs = [need for need in status["needs"] if need["day"] == today]
    for need in sorted(needs, key=lambda need: need["value"], reverse=True):      # the most valuable need first
        room = choose_room(need, market["rooms"])
        if room is None:
            continue
        start = choose_start(need, room)
        credits = choose_credits(need, status)
        if start is None or credits < 1:
            continue
        end = add_minutes(start, need["minutes"])
        if game.place_bid(room["room_id"], start, end, credits)["ok"]:
            status["open_bids_credits"] += credits    # this money is taken until the bids are cleared
            room["free_30min_starts"] = [s for s in room["free_30min_starts"] if not start <= s < end]


def choose_room(need, rooms):
    """Return one of `rooms`, or None to skip this need.

    need: {"minutes": 90, "group_size": 5, "screen": True, "value": 30, ...}
    room: {"room_id": "R103", "capacity": 6, "has_screen": True, "free_30min_starts": ["08:00", "08:30", ...]}
    """
    # Rule: the smallest room that fits and still has a free window. Bigger rooms stay for bigger groups.
    options = [room for room in rooms if fits(need, room) and free_starts(need, room)]
    return min(options, key=lambda room: room["capacity"], default=None)


def choose_start(need, room):
    """Return a start time such as "10:00", or None."""
    # Rule: the latest hour that is free. Most players start in the morning, so the evening is cheaper.
    return max(free_starts(need, room), default=None)


def choose_credits(need, status):
    """Return how many credits to bid: a whole number. 0 means no bid."""
    # Rule: half of what the need is worth. The other half stays as leftover credits.
    can_pay = status["balance"] - status["open_bids_credits"]
    return min(need["value"] // 2, can_pay)


def free_starts(need, room):
    """Every start time where the whole booking fits in this room."""
    return [start for start in room["free_30min_starts"] if is_free(room, start, need["minutes"])]


def fits(need, room):
    """Is the room good enough for this need?"""
    return room["capacity"] >= need["group_size"] and (room["has_screen"] or not need["screen"])


def is_free(room, start, minutes):
    """Is the room free from `start`, for `minutes`?"""
    for passed in range(0, minutes, 30):
        if add_minutes(start, passed) not in room["free_30min_starts"]:
            return False
    return True


def add_minutes(start, minutes):
    """add_minutes("10:30", 90) is "12:00"."""
    hour, minute = map(int, start.split(":"))
    total = hour * 60 + minute + minutes
    return f"{total // 60:02d}:{total % 60:02d}"
