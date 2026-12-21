"""My arena bot. Three decisions: the room, the hour and the price."""

import random


def play(game, phase):
    """The arena calls this twice a day: first with phase "bids", then with phase "trading"."""
    if phase == "bids":
        bid_for_today(game)


def bid_for_today(game):
    market = game.see_market()
    status = game.my_status()
    today = market["round"] - 1                       # needs count the days from 0 (Sunday)
    needs = [need for need in status["needs"] if need["day"] == today]
    for need in sorted(needs, key=lambda need: need["value"], reverse=True):  # best need first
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
    # Rule: any room that fits and has a free window. If everybody takes the smallest one, we all collide.
    options = [room for room in rooms if fits(need, room) and free_starts(need, room)]
    return random.choice(options) if options else None


def choose_start(need, room):
    """Return a start time such as "10:00", or None."""
    # Rule: any free hour. A fixed hour is easy to guess, and other bots choose it too.
    starts = free_starts(need, room)
    return random.choice(starts) if starts else None


def choose_credits(need, status):
    """Return how many credits to bid: a whole number. 0 means no bid."""
    # Rule: a third of what the need is worth, plus 2. The rest stays as leftover credits.
    can_pay = status["balance"] - status["open_bids_credits"]
    return min(need["value"] // 3 + 2, can_pay)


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
