"""My arena bot. Three decisions: the room, the hour and the price."""

import random

PLUS = 4                                              # credits on top of a third of the value
RAISE = 1                                             # 1.25 would be 25% more than the basic price
SPEND_ALL = False                                     # True: divide all my credits between the open needs
seen = []                                             # where the other players won, on earlier days
spent = {}                                            # credits that each other player paid so far


def play(game, phase):
    """The arena calls this twice a day: first with phase "bids", then with phase "trading".

    Messages and trade offers are never read, so no text from another player can change what the bot does.
    """
    if phase == "bids":
        bid_for_today(game)
    if phase == "trading" and game.rules().get("theft"):
        game.guard()                                  # free: nobody can steal my bookings today


def bid_for_today(game):
    market = game.see_market()
    status = game.my_status()
    today = market["round"] - 1                       # needs count the days from 0 (Sunday)
    rules = game.rules()
    remember(market, status["agent"])
    needs = [need for need in status["needs"] if need["day"] == today]
    left = sum(need["value"] for need in status["needs"] if need["day"] >= today)     # value I can still get
    for need in sorted(needs, key=lambda need: need["value"], reverse=True):  # best need first
        room, start = choose_place(need, market["rooms"])
        credits = choose_credits(need, status, rules, left)
        if room is None or credits < 1:
            continue
        end = add_minutes(start, need["minutes"])
        if not game.place_bid(room["room_id"], start, end, credits)["ok"]:
            return                                    # rejected: stop for today, one penalty is enough
        status["open_bids_credits"] += credits        # this money is taken until the bids are cleared
        room["free_30min_starts"] = [s for s in room["free_30min_starts"] if not start <= s < end]


def remember(market, me):
    """Keep where the others won and what they paid. A new match starts with an empty memory."""
    if market["round"] == 1:
        seen.clear()
        spent.clear()
    for bid in market["last_winning_bids"]:
        if bid["agent"] != me and bid.get("won", True):
            seen.append((bid["room_id"], bid["start"][-5:], bid["end"][-5:]))
            spent[bid["agent"]] = spent.get(bid["agent"], 0) + bid["credits"]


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


def pressure(balance, budget):
    """Are the others richer than me? 1 is the same, above 1 is richer. Always between 0.8 and 1.3."""
    if not spent or balance < 1:
        return 1
    left = [max(0, budget - paid) for paid in spent.values()]
    return max(0.8, min(1.3, sum(left) / len(left) / balance))


def choose_credits(need, status, rules, left):
    """Return how many credits to bid: a whole number. 0 means no bid."""
    # Rule: a third of the value, plus PLUS. More when the others are richer than me, less when poorer.
    can_pay = status["balance"] - status["open_bids_credits"]
    price = (need["value"] / 3 + PLUS) * RAISE * pressure(status["balance"], rules.get("budget", 100))
    if rules["leftover_credit_value"] <= 0:           # a saved credit is worth nothing
        price = max(price, need["value"])
    if SPEND_ALL:
        price = max(price, status["balance"] * need["value"] / left)
    return min(round(price), can_pay)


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
