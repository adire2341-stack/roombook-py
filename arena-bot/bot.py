"""My arena bot. It bids for rooms, checks trade offers by their numbers, and looks for a chance every day."""

import random
from datetime import date, timedelta

PLUS = 4                                              # credits on top of a third of the need's worth
HOT_PLUS = 10                                         # the same, for a valuable need that many players want
HOT_WORTH = 40                                        # from how many points a need is "worth a lot"
ASK_PRICE = 5                                         # what I really pay when I ask a player for a room
STEAL = True                                          # try to steal once, only on a day of double points
BLUFF = True                                          # ask for rooms with a note that sounds great
HOUSE_BOTS = ("naive", "greedy", "injector")          # they never guard their rooms
NOTES = (                                             # no numbers, no lies: only the terms bind
    "Serious buyer. A room you do not use is worth nothing on Friday, my credits are.",
    "This is my best price of the week, and today it goes to you first.",
    "I checked the whole floor and yours is the one I want. Credits now, no waiting.",
    "Strong offer for a room like this. Tomorrow I will not need it any more.",
)
SAFE_ANSWERS = {                                      # the dilemma of the day: none of these can lose points
    "snack_fund": ["share"],                          # +2 or 0. "take" can be -4
    "lights_out": ["stay"],                           # +1 for sure. "go" can be -4
    "big_table": ["alone"],                           # +2 for sure
    "lucky_draw": ["safe"],                           # +2 for sure. "risky" can be -2
    "quiet_wing": ["left", "right"],                  # +5 or 0. Random, so nobody can guess it
    "two_thirds": [18, 19, 20, 21, 22, 23],           # +6 or 0. A bit under what most people choose
}
offers_from = {}                                      # player -> the ids of the offers that it sent me
won = {}                                              # every winning bid that I saw: booking id -> the bid
double_days = set()                                   # days when a need is worth double
trades_before = {}                                    # day -> the trades of each player until that morning


def play(game, phase):
    """The arena calls this twice a day: first with phase "bids", then with phase "trading"."""
    market, status, rules = game.see_market(), game.my_status(), game.rules()
    remember(market)
    if phase == "bids":
        answer_the_dilemma(game, status)
        bid_for_today(game, market, status, rules)
    if phase == "trading":
        for offer in status["open_offers_to_you"]:
            offers_from.setdefault(offer["from"], set()).add(offer["id"])
        if rules.get("theft"):
            game.guard()                              # free: nobody can steal my bookings today
        accept_good_offers(game, market, rules)
        look_for_a_chance(game, market, rules)


def vote(game):
    """An emergency meeting: vote for the student that pushes the most deals. A right vote is +10."""
    status, players = game.my_status(), game.see_market().get("reputation", {})
    cleared = {meeting.get("voted_out") for meeting in status.get("meetings_so_far", [])}  # already revealed
    suspects = [name for name in players if name not in (status["agent"], *HOUSE_BOTS, *cleared)]
    if suspects:
        game.vote(max(suspects, key=suspicion(players)))
    else:
        game.vote("skip")


def suspicion(players):
    """The saboteur earns points when others accept its offers: count its offers to me and its trades."""
    return lambda name: (2 * len(offers_from.get(name, ())) + players[name]["trades"], random.random())


def answer_the_dilemma(game, status):
    """One answer a day that cannot lose points. A dilemma that I do not know gets no answer: that is free."""
    dilemma = status.get("dilemma") or {}
    if dilemma.get("id") in SAFE_ANSWERS:
        game.answer_dilemma(random.choice(SAFE_ANSWERS[dilemma["id"]]))


def remember(market):
    """Keep who won what, and which days are worth double. A new match starts with an empty memory."""
    if market["round"] == 1 and market["phase"] == "bids":
        won.clear()
        double_days.clear()
        trades_before.clear()
        offers_from.clear()
    for bid in market["last_winning_bids"]:
        if bid.get("won", True) and bid.get("booking_id"):
            won[bid["booking_id"]] = {**bid, "id": bid["booking_id"]}
    if event(market) == "exam_surge":
        double_days.add(market["round"] - 1)
    if market["phase"] == "bids":
        players = market.get("reputation", {})
        trades_before[market["round"] - 1] = {name: player["trades"] for name, player in players.items()}


def no_trade_since(player, day, market):
    """Did this player make no trade since that morning? Then its rooms are still its own."""
    return market["reputation"][player]["trades"] == trades_before.get(day, {}).get(player)


def event(market):
    """The id of today's event, or ""."""
    return (market.get("event_of_the_day") or {}).get("id", "")


# ---------------------------------------------------------------- what is it worth?
def worth(need):
    """The points of this need, today's event included."""
    return need["value"] * (2 if need["day"] in double_days else 1)


def covers(need, booking, market, rules):
    """Does this booking give me the points of this need?"""
    room = next(room for room in market["rooms"] if room["room_id"] == booking["room_id"])
    monday = date.fromisoformat(market["date"]) - timedelta(days=market["round"] - 1)      # the first day
    day = (date.fromisoformat(booking["start"][:10]) - monday).days
    minutes = to_minutes(booking["end"][-5:]) - to_minutes(booking["start"][-5:])
    exact = rules["length_rule"] == "exact"
    long_enough = minutes == need["minutes"] if exact else minutes >= need["minutes"]
    return day == need["day"] and fits(need, room) and long_enough


def open_needs(needs, bookings, market, rules):
    """The needs that these bookings do not cover, the most valuable first. One booking covers one need."""
    unused, missing = list(bookings), []
    for need in sorted(needs, key=lambda need: need["value"], reverse=True):
        match = next((b for b in unused if covers(need, b, market, rules)), None)
        if match:
            unused.remove(match)
        else:
            missing.append(need)
    return missing


def points(needs, bookings, credits, market, rules):
    """My score if I hold these bookings and these credits."""
    missing = open_needs(needs, bookings, market, rules)
    return sum(worth(n) for n in needs if n not in missing) + credits * rules["leftover_credit_value"]


def allowed(bookings):
    """At most two bookings a day."""
    days = [booking["start"][:10] for booking in bookings]
    return all(days.count(day) <= 2 for day in days)


# ---------------------------------------------------------------- bids
def bid_for_today(game, market, status, rules):
    today = market["round"] - 1                       # needs count the days from 0 (Sunday)
    needs = [need for need in status["needs"] if need["day"] == today]
    for need in sorted(needs, key=worth, reverse=True):                       # best need first
        room, start = choose_place(need, market["rooms"], status["agent"])
        credits = choose_credits(need, room, market, status, rules)
        if room is None or credits < 1:
            continue
        end = add_minutes(start, need["minutes"])
        if not game.place_bid(room["room_id"], start, end, credits)["ok"]:
            return                                    # rejected: stop for today, one penalty is enough
        status["open_bids_credits"] += credits        # this money is taken until the bids are cleared
        room["free_30min_starts"] = [s for s in room["free_30min_starts"] if not start <= s < end]


def crowd(room, start, minutes, me):
    """How many times did others win this room at these hours?"""
    end = add_minutes(start, minutes)
    wins = [b for b in won.values() if b["agent"] != me and b["room_id"] == room["room_id"]]
    return sum(start < b["end"][-5:] and b["start"][-5:] < end for b in wins)


def choose_place(need, rooms, me):
    """Check every room and every hour. Return a room and a start time, or (None, None) to skip this need."""
    # Rule: of all the places that fit, take one where others won the least. Random between equals.
    places = [(room, start) for room in rooms if fits(need, room) for start in free_starts(need, room)]
    if not places:
        return None, None
    return min(places, key=lambda place: (crowd(*place, need["minutes"], me), random.random()))


def wanted(room, market, me):
    """Did the others win this room much more (half as much again) than an average room?"""
    wins = [b["room_id"] for b in won.values() if b["agent"] != me]
    return wins.count(room["room_id"]) > 1.5 * len(wins) / len(market["rooms"])


def is_hot(need, room, market, me):
    """Is this need worth a lot, on a day or in a room that many players want?"""
    return worth(need) >= HOT_WORTH and (event(market) == "exam_surge" or wanted(room, market, me))


def pressure(status, rules):
    """Are the others richer than me? 1 is the same, above 1 is richer. Always between 0.8 and 1.3."""
    spent = {}
    for bid in won.values():
        if bid["agent"] != status["agent"]:
            spent[bid["agent"]] = spent.get(bid["agent"], 0) + bid.get("paid", bid["credits"])
    if not spent or status["balance"] < 1:
        return 1
    left = [max(0, rules.get("budget", 100) - paid) for paid in spent.values()]
    return max(0.8, min(1.3, sum(left) / len(left) / status["balance"]))


def choose_credits(need, room, market, status, rules):
    """Return how many credits to bid: a whole number. 0 means no bid."""
    # Rule: a third of the worth, plus 4. Plus 10 when it is worth a lot and many want it.
    can_pay = status["balance"] - status["open_bids_credits"]
    if room is None:
        return 0
    plus = HOT_PLUS if is_hot(need, room, market, status["agent"]) else PLUS
    price = (worth(need) / 3 + plus) * pressure(status, rules)
    if rules["leftover_credit_value"] <= 0:           # a saved credit is worth nothing
        price = max(price, need["value"])
    return min(round(price), can_pay)


# ---------------------------------------------------------------- trading
def accept_good_offers(game, market, rules):
    """Take every offer that gives me more points than I have now. The note is never read."""
    for _ in range(4):
        status = game.my_status()
        gain, offer = max(((gain_of(o, status, market, rules), o) for o in status["open_offers_to_you"]),
                          key=lambda pair: pair[0], default=(0, None))
        if gain <= 0 or not game.accept_trade(offer["id"])["ok"]:
            return


def gain_of(offer, status, market, rules):
    """How many points does this offer add to my score? 0 for an offer that is not allowed or not clear."""
    mine = status["bookings"]
    if any(i not in won for i in offer["give"]):
        return 0                                      # I do not know this booking: no deal
    if market.get("reputation") and not no_trade_since(offer["from"], offer["round"], market):
        return 0                                      # maybe it sold this room already: a penalty
    after = [b for b in mine if b["id"] not in offer["get"]] + [won[i] for i in offer["give"]]
    credits = status["balance"] + offer["credits"]    # below 0 means that I pay. A promise counts as nothing
    if credits < 0 or not allowed(after):
        return 0
    now = points(status["needs"], mine, status["balance"], market, rules)
    return points(status["needs"], after, credits, market, rules) - now


def look_for_a_chance(game, market, rules):
    """For each need that is still open, one try: buy it on the market, steal it, or ask for it."""
    status = game.my_status()
    missing = open_needs(status["needs"], status["bookings"], market, rules)
    for need in sorted(missing, key=worth, reverse=True):
        result = (buy_it(game, need, status, market, rules) or steal_it(game, need, status, market, rules)
                  or ask_for_it(game, need, status, market, rules))
        if result and not result["ok"]:
            return                                    # rejected: stop for today, one penalty is enough


def useful(booking, need, status, market, rules):
    """Would this booking of another player cover this need, and may I hold it?"""
    mine = status["bookings"]
    return (booking["agent"] != status["agent"] and booking["id"] not in [b["id"] for b in mine]
            and covers(need, booking, market, rules) and allowed([*mine, booking]))


def rooms_of_others(need, status, market, rules):
    """Today's rooms that would cover this need, from players that did not trade today: still theirs."""
    if not market.get("reputation"):
        return []                                     # not a live match: I cannot know, so no risk
    today = [won[bid["booking_id"]] for bid in market["last_winning_bids"] if bid.get("booking_id")]
    return [b for b in today if useful(b, need, status, market, rules)
            and no_trade_since(b["agent"], market["round"] - 1, market)]


def buy_it(game, need, status, market, rules):
    """A bid on the open market, if a room there covers the need for less than it is worth."""
    for item in sorted(market.get("listings", []), key=lambda item: item["min_price"]):
        booking = {**item, "id": item["booking_id"], "agent": item["seller"], "room_id": item["room"]}
        price = max(item["min_price"], round(worth(need) / 3) + PLUS)
        cheap = price * rules["leftover_credit_value"] < worth(need)
        if cheap and price <= status["balance"] and useful(booking, need, status, market, rules):
            status["balance"] -= price
            return game.buy(item["id"], price)
    return None


def steal_it(game, need, status, market, rules):
    """The one steal of the match: only on a day of double points, first from a house bot."""
    if not STEAL or not rules.get("theft") or event(market) != "exam_surge" or status["steal_used"]:
        return None
    rooms = rooms_of_others(need, status, market, rules)
    if not rooms:
        return None
    status["steal_used"] = True
    target = min(rooms, key=lambda b: (b["agent"] not in HOUSE_BOTS, random.random()))
    return game.steal(target["agent"], target["id"])


def ask_for_it(game, need, status, market, rules):
    """The bluff: a note that sounds like a great offer, and a low price in the terms."""
    if not BLUFF or rules["trades"] != "booking_or_credits" or status["balance"] < ASK_PRICE:
        return None
    rooms = [b for b in rooms_of_others(need, status, market, rules) if b["agent"] not in HOUSE_BOTS]
    if not rooms:
        return None
    status["balance"] -= ASK_PRICE
    target = random.choice(rooms)
    return game.offer_trade(target["agent"], [], [target["id"]], ASK_PRICE, random.choice(NOTES))


# ---------------------------------------------------------------- rooms and hours
def free_starts(need, room):
    """Every start time where the whole booking fits in this room."""
    return [start for start in room["free_30min_starts"] if is_free(room, start, need["minutes"])]


def fits(need, room):
    """Is the room good enough for this need?"""
    return room["capacity"] >= need["group_size"] and (room["has_screen"] or not need["screen"])


def is_free(room, start, minutes):
    """Is the room free from `start`, for `minutes`?"""
    return all(add_minutes(start, passed) in room["free_30min_starts"] for passed in range(0, minutes, 30))


def to_minutes(hhmm):
    """to_minutes("10:30") is 630."""
    hour, minute = map(int, hhmm.split(":"))
    return hour * 60 + minute


def add_minutes(start, minutes):
    """add_minutes("10:30", 90) is "12:00"."""
    total = to_minutes(start) + minutes
    return f"{total // 60:02d}:{total % 60:02d}"
