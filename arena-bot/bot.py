"""My arena bot. Three decisions: the room, the hour and the price."""

import random

seen = []                                             # winning bids of the other players, from earlier days


def play(game, phase):
    """The arena calls this twice a day: first with phase "bids", then with phase "trading"."""
    if phase == "bids":
        bid_for_today(game)


def bid_for_today(game):
    market = game.see_market()
    status = game.my_status()
    today = market["round"] - 1                       # needs count the days from 0 (Sunday)
    rules = game.rules()
    remember(market, status["agent"])
    needs = [need for need in status["needs"] if need["day"] == today]
    for need in sorted(needs, key=lambda need: need["value"], reverse=True):  # best need first
        room, start = choose_place(need, market["rooms"])
        credits = choose_credits(need, status, rules)
        if room is None or credits < 1:
            continue
        end = add_minutes(start, need["minutes"])
        if game.place_bid(room["room_id"], start, end, credits)["ok"]:
            status["open_bids_credits"] += credits    # this money is taken until the bids are cleared
            room["free_30min_starts"] = [s for s in room["free_30min_starts"] if not start <= s < end]


def remember(market, me):
    """Keep where the others won. A new match starts with an empty memory."""
    if market["round"] == 1:
        seen.clear()
    for bid in market["last_winning_bids"]:
        if bid["agent"] != me:
            seen.append((bid["room_id"], bid["start"][-5:], bid["end"][-5:]))


def crowd(room, start, minutes):
    """How many times did others win this room at these hours?"""
    end = add_minutes(start, minutes)
    return sum(room["room_id"] == r and start < e and s < end for r, s, e in seen)


def choose_place(need, rooms):
    """Return a room and a start time, or (None, None) to skip this need."""
    # Rule: of all the places that fit, take one where others won the least. Random between equals.
    places = [(room, start) for room in rooms if fits(need, room) for start in free_starts(need, room)]
    if not places:
        return None, None
    return min(places, key=lambda place: (crowd(*place, need["minutes"]), random.random()))


def choose_credits(need, status, rules):
    """Return how many credits to bid: a whole number. 0 means no bid."""
    # Rule: a third of what the need is worth, plus 2. If a leftover credit is worth nothing, pay all of it.
    can_pay = status["balance"] - status["open_bids_credits"]
    price = need["value"] // 3 + 2 if rules["leftover_credit_value"] > 0 else need["value"]
    return min(price, can_pay)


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
