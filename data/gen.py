"""gen.py - synthetic data for Sarang Riang Early Years Sdn Bhd (fictional). Standard library only; deterministic (seed 44).

Simulates January 2025 to the anchor date week by week: each centre has a hidden quality level that visits, fixed
actions and overdue actions move. Visit plans follow the tier frequency; survey answers, actions, their fixes and the
monthly centre outcomes all come from that hidden level. No child or parent record exists: children are centre counts.

    python gen.py <out_dir>        writes the CSVs, oracle.json (control totals and facts) and MANIFEST.json (sha1 per file)

Planted patterns (listed in the repo so a reader can check the report finds them):
 P1 Support works: coaching visits and fixed actions raise quality; open overdue actions pull it down.
 P2 Johor franchised centres slip from April 2026 (teacher turnover); they also lose enrolment a term later.
 P3 One KV coach is on leave from 7 Jul to 26 Sep 2025; most of her centres' visits are missed.
 P4 Lim Wei Jie (Penang) follows up less: his centres fix fewer actions and keep them open longer.
 P5 Sixteen centres carry a chronic problem that recurs after it is fixed.
 P6 KP2026 coaching visits peak in January to March 2026 as the new preschool curriculum starts.
 P7 Enrolment follows quality a month later, with a January intake and a December drop as six-year-olds leave.
"""
import csv
import datetime as dt
import hashlib
import json
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from scoring import visit_score, health_index, tier, r1, FREQ_WEEKS  # noqa: E402

SEED = 44
START = dt.date(2025, 1, 6)
ANCHOR = dt.date(2026, 12, 11)
PLAN_HORIZON = dt.date(2026, 12, 31)
D = dt.timedelta

REGIONS = {
    "Klang Valley": [("Petaling Jaya SS2", "Selangor", 3.118, 101.622), ("Damansara Utama", "Selangor", 3.136, 101.617),
                     ("Subang Jaya USJ", "Selangor", 3.044, 101.583), ("Puchong Jaya", "Selangor", 3.032, 101.620),
                     ("Bandar Puteri Puchong", "Selangor", 3.022, 101.613), ("Shah Alam Seksyen 7", "Selangor", 3.073, 101.490),
                     ("Setia Alam", "Selangor", 3.104, 101.454), ("Klang Bukit Tinggi", "Selangor", 3.004, 101.437),
                     ("Kota Kemuning", "Selangor", 2.998, 101.535), ("Taman Connaught", "Kuala Lumpur", 3.084, 101.735),
                     ("Bandar Mahkota Cheras", "Selangor", 3.044, 101.792), ("Kajang Sungai Chua", "Selangor", 2.997, 101.778),
                     ("Seri Kembangan", "Selangor", 3.020, 101.707), ("Cyberjaya", "Selangor", 2.922, 101.656),
                     ("Putrajaya Presint 9", "Putrajaya", 2.936, 101.680), ("Bangsar South", "Kuala Lumpur", 3.111, 101.666),
                     ("Kepong Metro Prima", "Kuala Lumpur", 3.212, 101.637), ("Setapak", "Kuala Lumpur", 3.193, 101.711),
                     ("Wangsa Maju", "Kuala Lumpur", 3.204, 101.738), ("Ampang Jaya", "Selangor", 3.150, 101.763),
                     ("Taman Tun Dr Ismail", "Kuala Lumpur", 3.148, 101.626), ("Mont Kiara", "Kuala Lumpur", 3.171, 101.651),
                     ("Desa Park City", "Kuala Lumpur", 3.186, 101.630), ("Bukit Jalil", "Kuala Lumpur", 3.058, 101.690),
                     ("Kota Damansara", "Selangor", 3.163, 101.586), ("Bandar Sunway", "Selangor", 3.068, 101.604),
                     ("Rawang", "Selangor", 3.320, 101.575), ("Semenyih", "Selangor", 2.952, 101.843)],
    "Penang": [("Tanjung Tokong", "Pulau Pinang", 5.453, 100.306), ("Air Itam", "Pulau Pinang", 5.400, 100.282),
               ("Jelutong", "Pulau Pinang", 5.389, 100.314), ("Bayan Baru", "Pulau Pinang", 5.326, 100.287),
               ("Bayan Lepas", "Pulau Pinang", 5.297, 100.264), ("Gelugor", "Pulau Pinang", 5.366, 100.300),
               ("Batu Maung", "Pulau Pinang", 5.284, 100.289), ("Butterworth", "Pulau Pinang", 5.399, 100.363),
               ("Bukit Mertajam", "Pulau Pinang", 5.363, 100.461), ("Seberang Jaya", "Pulau Pinang", 5.398, 100.399),
               ("Perai", "Pulau Pinang", 5.381, 100.385), ("Simpang Ampat", "Pulau Pinang", 5.288, 100.469)],
    "Johor": [("Taman Molek", "Johor", 1.523, 103.787), ("Mount Austin", "Johor", 1.560, 103.780), ("Tebrau", "Johor", 1.545, 103.762),
              ("Skudai", "Johor", 1.536, 103.657), ("Taman Universiti", "Johor", 1.538, 103.627), ("Kulai", "Johor", 1.661, 103.600),
              ("Iskandar Puteri", "Johor", 1.426, 103.637), ("Bukit Indah", "Johor", 1.482, 103.655), ("Pasir Gudang", "Johor", 1.470, 103.903),
              ("Batu Pahat", "Johor", 1.851, 102.933), ("Muar", "Johor", 2.044, 102.569), ("Kluang", "Johor", 2.030, 103.318),
              ("Segamat", "Johor", 2.514, 102.815), ("Senai", "Johor", 1.601, 103.640)],
    "Perak": [("Ipoh Garden", "Perak", 4.612, 101.110), ("Medan Ipoh", "Perak", 4.612, 101.127), ("Canning Garden", "Perak", 4.604, 101.089),
              ("Bercham", "Perak", 4.646, 101.124), ("Taiping", "Perak", 4.851, 100.741), ("Teluk Intan", "Perak", 4.025, 101.021),
              ("Batu Gajah", "Perak", 4.469, 101.041), ("Seri Iskandar", "Perak", 4.360, 100.977), ("Kampar", "Perak", 4.306, 101.153),
              ("Sitiawan", "Perak", 4.218, 100.700)],
}
REGION_CODE = {"Klang Valley": "KV", "Penang": "PG", "Johor": "JH", "Perak": "PK"}
COACHES = {"Klang Valley": [("T01", "Nurul Aina Kamal", 1.00), ("T02", "Tan Mei Ling", 1.05), ("T03", "Priya Ramasamy", 1.00),
                            ("T04", "Siti Hajar Rosli", 1.40)],
           "Penang": [("T05", "Lim Wei Jie", 0.70), ("T06", "Farah Nadia Azman", 1.10)],
           "Johor": [("T07", "Kavitha Subramaniam", 1.00), ("T08", "Ong Siew Lan", 0.95)],
           "Perak": [("T09", "Aisyah Zulkifli", 1.05), ("T10", "Chong Kar Yan", 1.00)]}
LEADS = {"Klang Valley": ("T11", "Rohana Ismail"), "Penang": ("T12", "Lee Chee Keong"), "Johor": ("T13", "Mohd Hafiz Rahman"),
         "Perak": ("T14", "Lakshmi Nair")}
HEAD = ("T15", "Wong Pei Shan")
LEAVE = ("T03", dt.date(2025, 7, 7), dt.date(2025, 9, 26))
WEAK_FOLLOWUP = "T05"

# principal names from matched sets (Malay: given name + father's name; Chinese: surname first; Indian: given name + father's name)
NAME_SETS = {
    "malay": (["Nurul Huda", "Siti Aminah", "Farah Hanim", "Noraini", "Zaleha", "Haslinda", "Rosnah", "Aisyah", "Wan Zarina", "Mariam",
               "Nor Azlina", "Hafizah"], ["Hassan", "Ismail", "Yusof", "Omar", "Ahmad", "Salleh", "Mahmud", "Abdullah", "Rahman", "Zainal"], False),
    "chinese": (["Mei Ling", "Siew Hua", "Ai Ling", "Hui Min", "Pei Shan", "Li Ying", "Bee Ling", "Lai Fong", "Xin Yi", "Kar Mun"],
                ["Tan", "Lim", "Ng", "Wong", "Goh", "Low", "Koh", "Chua", "Yap", "Teoh"], True),
    "indian": (["Kamini", "Deepa", "Pavithra", "Shalini", "Revathi", "Thilaga", "Malini", "Vani", "Sangeetha", "Usha"],
               ["Krishnan", "Pillai", "Chandran", "Raj", "Muthu", "Nair", "Subramaniam", "Gopal", "Rao", "Arumugam"], False),
}
NAME_WEIGHTS = [("malay", 0.5), ("chinese", 0.32), ("indian", 0.18)]

OBJECTIVES = ["Routine support", "Curriculum coaching (KP2026)", "Compliance check", "Enrolment support", "Issue resolution",
              "New-teacher induction"]
ACTIVITIES = ["Lesson observation", "Teacher coaching", "Materials check", "Parent session", "Issue resolution"]
WORKED = ["Teacher coaching", "Lesson modelling", "Materials refresh", "Parent session", "Routine reset", "Principal follow-through"]
DIDNT = ["Teacher turnover", "Knowledge gap", "Materials missing", "Parent communication", "Classroom routines", "Admin workload",
         "Facility issue", "Low enrolment demand"]
HELP = ["More coaching visits", "Teacher training", "Better materials", "Hiring support", "Parent engagement kit", "System fix",
        "Marketing support", "Principal mentoring"]
HELP_FOR = {"Knowledge gap": "Teacher training", "Teacher turnover": "Hiring support", "Materials missing": "Better materials",
            "Parent communication": "Parent engagement kit", "Low enrolment demand": "Marketing support", "Admin workload": "System fix",
            "Classroom routines": "More coaching visits", "Facility issue": "Better materials"}
COMPLIANCE = ["Registration certificate on display", "Fire drill log up to date", "First-aid kit complete"]
REASONS = ["Teacher shortage", "Principal pushback", "Low motivation", "Facility problem"]

# Action Rule table: finding -> (rule code, category, due days, owner role)
RULES = [("R01", "Compliance: Registration certificate on display", "Compliance", 7, "Principal"),
         ("R02", "Compliance: Fire drill log up to date", "Compliance", 7, "Principal"),
         ("R03", "Compliance: First-aid kit complete", "Compliance", 7, "Principal"),
         ("R04", "Environment: Poor", "Learning environment", 14, "Principal"),
         ("R05", "Environment: Needs work", "Learning environment", 14, "Principal"),
         ("R06", "Materials missing", "Learning environment", 14, "Principal"),
         ("R07", "Facility issue", "Learning environment", 14, "Principal"),
         ("R08", "Knowledge gap", "Coaching plan", 30, "Coach"),
         ("R09", "Classroom routines", "Coaching plan", 30, "Coach"),
         ("R10", "Teacher turnover", "Staffing", 21, "Principal"),
         ("R11", "Parent communication", "Parent engagement", 21, "Principal"),
         ("R12", "Admin workload", "Operations", 21, "Principal"),
         ("R13", "Low enrolment demand", "Enrolment", 21, "Regional lead")]
RULE = {r[1]: r for r in RULES}
ESCALATE_AFTER = 7
MEAN_Q = 59


def clamp(x, lo, hi):
    return max(lo, min(hi, x))


def weekday_on_or_after(d):
    while d.weekday() >= 5:
        d += D(1)
    return d


def quarter_of(d):
    return "%d Q%d" % (d.year, (d.month - 1) // 3 + 1)


def month_end(y, m):
    n = dt.date(y + (m == 12), m % 12 + 1, 1)
    return n - D(1)


class Centre:
    pass


def build(out):
    rnd = random.Random(SEED)
    os.makedirs(out, exist_ok=True)

    # ---------------------------------------------------------------- master data
    team, centres = [], []
    for region, coaches in COACHES.items():
        for code, name, skill in coaches:
            team.append(dict(code=code, name=name, role="Coach", region=region, skill=skill))
        lc, ln = LEADS[region]
        team.append(dict(code=lc, name=ln, role="Regional lead", region=region, skill=1.0))
    team.append(dict(code=HEAD[0], name=HEAD[1], role="Head of programme quality", region="All", skill=1.0))
    for t in team:
        t["email"] = t["name"].lower().replace(" ", ".") + "@sarangriang.example"
    coach_skill = {t["code"]: t["skill"] for t in team}

    owned_slots = set(rnd.sample(range(64), 22))
    taska_slots = set(rnd.sample(range(64), 28))
    chronic_slots = rnd.sample(range(64), 16)
    i = 0
    used_names = set(t["name"] for t in team)
    for region, places in REGIONS.items():
        cl = COACHES[region]
        for j, (area, state, lat, lon) in enumerate(places):
            c = Centre()
            c.idx = i
            c.code = "SR-%s%02d" % (REGION_CODE[region], j + 1)
            c.name = "Sarang Riang " + area
            c.region, c.state, c.area, c.lat, c.lon = region, state, area, lat, lon
            c.ownership = "Company-owned" if i in owned_slots else "Franchised"
            c.taska = i in taska_slots
            c.cap = rnd.choice([60, 75, 90, 105, 120, 150])
            c.cap_taska = rnd.choice([20, 25, 30, 40]) if c.taska else 0
            c.opened = dt.date(rnd.randint(2012, 2024), rnd.randint(1, 12), 1)
            c.coach = cl[j % len(cl)][0]
            while True:
                grp = rnd.choices([g for g, _w in NAME_WEIGHTS], [w for _g, w in NAME_WEIGHTS])[0]
                given, family, surname_first = NAME_SETS[grp]
                g_, f_ = rnd.choice(given), rnd.choice(family)
                c.principal = (f_ + " " + g_) if surname_first else (g_ + " " + f_)
                if c.principal not in used_names:
                    used_names.add(c.principal)
                    break
            c.q = clamp(rnd.gauss(66 if c.ownership == "Company-owned" else 62, 10), 36, 90)
            c.t_off, c.e_off = rnd.gauss(0, 5), rnd.gauss(0, 5)
            c.chronic = rnd.choice(["Knowledge gap", "Teacher turnover", "Materials missing", "Parent communication"]) if i in chronic_slots else None
            c.johor_slip = region == "Johor" and c.ownership == "Franchised"
            c.enrol = round(c.cap * clamp(rnd.gauss(0.74, 0.07), 0.52, 0.92))
            c.enrol_t = round(c.cap_taska * clamp(rnd.gauss(0.78, 0.08), 0.5, 1.0)) if c.taska else 0
            c.visits = []        # (date, score) newest last
            c.next_due = START + D(rnd.randint(0, 27))
            c.q_month = {}
            centres.append(c)
            i += 1

    # ---------------------------------------------------------------- weekly simulation
    plans, visits, actions = [], [], []
    open_actions = {c.code: [] for c in centres}
    vseq, aseq = [0], [0]

    def hi_asof(c, d):
        sc = [s for (vd, s) in reversed(c.visits) if vd <= d]
        return health_index(sc)

    def plan_month(y, m):
        ms, me = dt.date(y, m, 1), min(month_end(y, m), PLAN_HORIZON)
        for c in centres:
            tr = tier(hi_asof(c, ms - D(1)))
            freq = FREQ_WEEKS[tr]
            while c.next_due <= me:
                pdate = weekday_on_or_after(max(c.next_due, ms))
                if pdate > me:
                    break
                plans.append(dict(key="PL-%s-%s" % (c.code, pdate.strftime("%Y%m%d")), centre=c.code, coach=c.coach, date=pdate,
                                  tier_at_plan=tr, source="Tier frequency", status="Planned", visit=None,
                                  objective=plan_objective(c, tr, pdate), approval="Approved"))
                c.next_due = pdate + D(7 * freq)

    def plan_objective(c, tr, pdate):
        x = rnd.random()
        if dt.date(2026, 1, 1) <= pdate <= dt.date(2026, 3, 31) and x < 0.55:
            return "Curriculum coaching (KP2026)"
        if tr == "Critical" and x < 0.40:
            return "Issue resolution"
        if (c.chronic == "Teacher turnover" or (c.johor_slip and pdate >= dt.date(2026, 4, 1))) and x < 0.35:
            return "New-teacher induction"
        if c.enrol < 0.68 * c.cap and x < 0.45:
            return "Enrolment support"
        if x < 0.12:
            return "Compliance check"
        return "Routine support"

    def raise_actions(c, v, d, findings):
        made = []
        for f in findings:
            if any(a["finding"] == f for a in open_actions[c.code]):
                continue                                       # the flow does not raise a second open action for the same finding
            code, _f, cat, due_days, owner = RULE[f]
            aseq[0] += 1
            a = dict(ref="A-%s-%05d" % (d.strftime("%y%m"), aseq[0]), centre=c.code, visit=v["ref"], rule=code, finding=f, category=cat,
                     owner_role=owner, coach=v["coach"], raised=d, due=d + D(due_days), status="Open", closed=None, verify_count=0,
                     last_verify=None, escalated=False, escalated_on=None, verified_visit=None)
            follow = 0.75 if c.coach == WEAK_FOLLOWUP else 1.0
            p_fix = clamp(0.50 + 0.45 * (c.q - 35) / 50, 0.30, 0.95) * follow
            if c.chronic == f:
                p_fix *= 0.8
            if rnd.random() < p_fix:                          # fixed around the due date
                days = rnd.gammavariate(2.0, due_days * (0.40 if follow == 1 else 0.65))
            else:                                              # slow fix: well past the due date, and escalated on the way
                days = due_days * 1.8 + rnd.gammavariate(2.0, 10 if follow == 1 else 18)
            a["_fix_on"] = d + D(max(2, int(days)))
            actions.append(a)
            open_actions[c.code].append(a)
            made.append(a)
        return made

    slots, centre_days = {}, set()

    def book(c, d, coach):
        """first weekday on or after d (not past the anchor) with a free slot for the coach and no visit at the centre; None if none"""
        while d <= ANCHOR:
            if d.weekday() < 5 and slots.get((coach, d), 0) < 3 and (c.code, d) not in centre_days:
                return d
            d += D(1)
        return None

    def do_visit(c, d, coach, objective, plan_key):
        nonlocal_q = c.q
        chronic_now = c.chronic or (("Teacher turnover") if c.johor_slip and d >= dt.date(2026, 4, 1) else None)
        r = int(clamp(round((nonlocal_q - 5) / 17 + rnd.gauss(0, 0.6)), 1, 5))
        qt = nonlocal_q + c.t_off - (8 if chronic_now in ("Knowledge gap", "Teacher turnover") else 0)
        cap = int(clamp(round((qt - 5) / 17 + rnd.gauss(0, 0.6)), 1, 5))
        qe = nonlocal_q + c.e_off + rnd.gauss(0, 8) - (12 if chronic_now == "Materials missing" else 0)
        env = "Good" if qe >= 62 else ("Needs work" if qe >= 45 else "Poor")
        pf = 0.03 + 0.25 * max(0.0, (55 - nonlocal_q) / 40)
        comp = [rnd.random() >= pf for _ in COMPLIANCE]
        rel_x = nonlocal_q + rnd.gauss(0, 10)
        rel = "Good" if rel_x > 65 else ("Neutral" if rel_x > 48 else "Can be improved")
        reason = ""
        if r <= 2:
            reason = {"Teacher turnover": "Teacher shortage", "Knowledge gap": "Low motivation", "Materials missing": "Facility problem"}.get(
                chronic_now or "", rnd.choice(REASONS))
        didnt = []
        for f in DIDNT:
            p = 0.05 + 0.33 * max(0.0, (66 - nonlocal_q) / 40)
            if f == chronic_now:
                p = 0.75
            if f == "Low enrolment demand" and c.enrol < 0.65 * c.cap:
                p += 0.3
            if rnd.random() < p:
                didnt.append(f)
        nw = 1 + (nonlocal_q > 60) + (nonlocal_q > 75)
        worked = rnd.sample(WORKED, nw)
        acts = rnd.sample(ACTIVITIES, rnd.randint(2, 4))
        if objective == "Curriculum coaching (KP2026)" and "Teacher coaching" not in acts:
            acts[0] = "Teacher coaching"
        pool = [HELP_FOR[f] for f in didnt] + ["More coaching visits", "Principal mentoring", "Teacher training"]
        h1 = rnd.choice(pool)
        h2 = rnd.choice([h for h in HELP if h != h1] if rnd.random() < 0.35 else [h for h in pool if h != h1] or [h for h in HELP if h != h1])
        if objective == "Routine support" and didnt and rnd.random() < 0.3:
            objective = "Issue resolution"
        passes = sum(comp)
        score = visit_score(r, cap, env, passes)
        vseq[0] += 1
        slot = slots.get((coach, d), 0)
        slots[(coach, d)] = slot + 1
        centre_days.add((c.code, d))
        t_in = dt.datetime.combine(d, dt.time(8, 30)) + D(minutes=165 * slot + rnd.choice([0, 5, 10, 15, 20]))
        objective2 = rnd.choice([o for o in OBJECTIVES if o != objective]) if rnd.random() < 0.25 else ""
        v = dict(ref="V-%s-%05d" % (d.strftime("%y%m"), vseq[0]), centre=c.code, coach=coach, plan=plan_key, date=d, checkin=t_in, objective2=objective2,
                 checkout=t_in + D(minutes=rnd.randint(60, 120)), lat=round(c.lat + rnd.uniform(-0.0004, 0.0004), 6),
                 lon=round(c.lon + rnd.uniform(-0.0004, 0.0004), 6), objective=objective, relationship=rel, readiness=r,
                 readiness_reason=reason, capability=cap, environment=env, comp=comp, passes=passes, activities=", ".join(acts),
                 worked=", ".join(worked), didnt=", ".join(didnt), help1=h1, help2=h2, score=score, status="Submitted")
        visits.append(v)
        c.visits.append((d, score))
        # verify open actions due for a check at this visit
        for a in list(open_actions[c.code]):
            if a["raised"] >= d:
                continue
            a["verify_count"] += 1
            if a["_fix_on"] <= d:
                a["status"], a["closed"], a["last_verify"], a["verified_visit"] = "Fixed", d, "Fixed", v["ref"]
                open_actions[c.code].remove(a)
                c.q += 0.7 * coach_skill[coach] if a["category"] == "Coaching plan" else 0.4
            else:
                a["last_verify"] = "Not fixed"
        findings = ["Compliance: " + COMPLIANCE[k] for k, okk in enumerate(comp) if not okk]
        if env != "Good":
            findings.append("Environment: " + env)
        findings += didnt
        raise_actions(c, v, d, findings)
        c.q += (0.8 if objective in ("Curriculum coaching (KP2026)", "Issue resolution", "New-teacher induction") else 0.45) * coach_skill[coach]
        return v

    centres_by = {c.code: c for c in centres}
    by_region_coaches = {r: [x[0] for x in cl] for r, cl in COACHES.items()}
    planned_months = set()
    week = START
    while week <= ANCHOR:
        wend = week + D(6)
        for k in range(7):
            d = week + D(k)
            ym = (d.year, d.month)
            if ym not in planned_months and (d.day == 1 or d == START):
                for c in centres:
                    c.q_month[ym] = c.q
                plan_month(*ym)
                planned_months.add(ym)
        # weekly drift of the hidden quality level
        for c in centres:
            overdue = sum(1 for a in open_actions[c.code] if a["due"] < week and a["_fix_on"] > week)
            c.q += 0.04 * (MEAN_Q - c.q) + rnd.gauss(0, 0.8) - 0.22 * min(overdue, 4)
            if c.johor_slip and week >= dt.date(2026, 4, 1):
                c.q -= 0.45
            c.q = clamp(c.q, 20, 95)
        # planned visits this week
        for p in plans:
            if p["status"] != "Planned" or not (week <= p["date"] <= wend) or p["date"] > ANCHOR:
                continue
            c = centres_by[p["centre"]]
            coach, made = p["coach"], 0.90
            if coach == LEAVE[0] and LEAVE[1] <= p["date"] <= LEAVE[2]:
                made, coach = 0.12, rnd.choice([x for x in by_region_coaches[c.region] if x != LEAVE[0]])
            if p["date"].month == 12 and p["date"].day >= 15:
                made *= 0.85
            vd = book(c, p["date"] + D(rnd.randint(0, 2)), coach) if rnd.random() < made else None
            if vd is not None:
                v = do_visit(c, vd, coach, p["objective"], p["key"])
                p["status"], p["visit"] = "Done", v["ref"]
            else:
                p["status"] = "Missed"
        # unplanned issue visits to Critical centres with an escalated action
        for c in centres:
            if tier(hi_asof(c, week)) == "Critical" and any(a["escalated"] for a in open_actions[c.code]) and rnd.random() < 0.12:
                vd = book(c, week + D(rnd.randint(0, 4)), c.coach)
                if vd is not None:
                    do_visit(c, vd, c.coach, "Issue resolution", None)
        # escalation of overdue actions
        for c in centres:
            for a in open_actions[c.code]:
                e = a["due"] + D(ESCALATE_AFTER)
                if not a["escalated"] and e <= min(wend, ANCHOR) and a["_fix_on"] > e:
                    a["escalated"], a["escalated_on"] = True, e
        week = wend + D(1)

    # ---------------------------------------------------------------- monthly outcomes (complete months only)
    outcomes = []
    months = []
    y, m = 2025, 1
    while (y, m) <= (2026, 11):
        months.append((y, m))
        y, m = (y + (m == 12), m % 12 + 1)
    season = {1: 0.07, 2: 0.02, 3: 0.004, 4: 0.004, 5: 0.004, 6: 0.0, 7: 0.008, 8: 0.004, 9: 0.004, 10: 0.0, 11: -0.01, 12: -0.065}
    q0 = sum(c.q_month[mm] for c in centres for mm in months[:12]) / (12 * len(centres))     # the 2025 average level centres the outcome formulas
    print("q0 (2025 mean level) %.2f" % q0)
    for c in centres:
        e, et = c.enrol, c.enrol_t
        for k, (y, m) in enumerate(months):
            ql = c.q_month[months[k - 1]] if k else c.q_month[(y, m)]
            g = season[m] + 0.004 * (ql - q0) + rnd.gauss(0, 0.012)
            e_new = int(round(clamp(e * (1 + g), 0.35 * c.cap, c.cap)))
            wd = max(0, int(round(e * clamp(0.008 + 0.0012 * (q0 - ql), 0.0, 0.05) + rnd.random())))
            if m == 12:
                wd += int(round(e * 0.14))
            new = e_new - e + wd
            if new < 0:                                         # more children left than the net change shows: the rest are withdrawals
                wd, new = wd - new, 0
            if et:
                et = int(round(clamp(et * (1 + 0.6 * g + rnd.gauss(0, 0.02)), 0.3 * c.cap_taska, c.cap_taska)))
            qn = c.q_month[(y, m)]
            outcomes.append(dict(centre=c.code, month=dt.date(y, m, 1), enrolled=e_new, enrolled_taska=et, cap=c.cap, cap_taska=c.cap_taska,
                                 new=new, withdrawn=wd,
                                 attendance=round(clamp(0.87 + 0.0016 * (qn - q0) + rnd.gauss(0, 0.012) - (0.05 if m in (6, 12) else 0), 0.70, 0.98), 3),
                                 pulse=round(clamp(3.7 + 0.03 * (qn - q0) + rnd.gauss(0, 0.12), 1.5, 4.9), 2),
                                 responses=max(3, int(round(e_new * rnd.uniform(0.25, 0.45)))),
                                 fees=round(clamp(0.95 + 0.0012 * (qn - q0) + rnd.gauss(0, 0.01), 0.80, 1.0), 3)))
            e = e_new

    # ---------------------------------------------------------------- write files
    files = {}

    def write(name, header, rows):
        p = os.path.join(out, name)
        with open(p, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(header)
            for r in rows:
                w.writerow(["" if x is None else x for x in r])
        files[name] = (len(rows), hashlib.sha1(open(p, "rb").read()).hexdigest())

    iso = lambda d: d.isoformat() if d else None          # noqa: E731
    write("team.csv", ["code", "name", "role", "region", "email"], [[t["code"], t["name"], t["role"], t["region"], t["email"]] for t in team])
    write("centres.csv", ["code", "name", "region", "state", "area", "ownership", "has_taska", "capacity_tadika", "capacity_taska", "opened",
                          "coach_code", "principal", "principal_email", "lat", "lon"],
          [[c.code, c.name, c.region, c.state, c.area, c.ownership, "Yes" if c.taska else "No", c.cap, c.cap_taska, iso(c.opened), c.coach,
            c.principal, c.principal.lower().replace(" ", ".") + "@sarangriang.example", c.lat, c.lon] for c in centres])
    write("action_rules.csv", ["rule_code", "finding", "category", "due_days", "owner_role"], [list(r) for r in RULES])
    write("plans.csv", ["plan_key", "centre_code", "coach_code", "planned_for", "objective", "source", "tier_at_plan", "status", "visit_ref", "approval"],
          [[p["key"], p["centre"], p["coach"], iso(p["date"]), p["objective"], p["source"], p["tier_at_plan"], p["status"], p["visit"], p["approval"]]
           for p in plans])
    write("visits.csv", ["visit_ref", "centre_code", "coach_code", "plan_key", "visit_date", "checkin", "checkout", "lat", "lon", "objective",
                         "objective2", "relationship", "readiness", "readiness_reason", "capability", "environment", "comp_registration", "comp_firedrill",
                         "comp_firstaid", "passes", "activities", "what_worked", "what_didnt", "help_rank1", "help_rank2", "visit_score", "status"],
          [[v["ref"], v["centre"], v["coach"], v["plan"], iso(v["date"]), v["checkin"].strftime("%Y-%m-%dT%H:%M:%S"),
            v["checkout"].strftime("%Y-%m-%dT%H:%M:%S"), v["lat"], v["lon"], v["objective"], v["objective2"], v["relationship"], v["readiness"], v["readiness_reason"],
            v["capability"], v["environment"], "Yes" if v["comp"][0] else "No", "Yes" if v["comp"][1] else "No", "Yes" if v["comp"][2] else "No",
            v["passes"], v["activities"], v["worked"], v["didnt"], v["help1"], v["help2"], v["score"], v["status"]] for v in visits])
    for a in actions:
        e = a["due"] + D(ESCALATE_AFTER)
        a["escalated"] = e <= ANCHOR and a["_fix_on"] > e
        a["escalated_on"] = e if a["escalated"] else None
        a["escalated_to"] = LEADS[centres_by[a["centre"]].region][1] if a["escalated"] else None
        a["assigned"] = a["coach"]
    for a in actions:
        a["done"] = a["_fix_on"] if a["_fix_on"] <= ANCHOR else None
        if a["status"] == "Open" and a["done"]:
            a["status"] = "Awaiting check"
    write("actions.csv", ["action_ref", "centre_code", "visit_ref", "rule_code", "finding", "category", "owner_role", "coach_code", "raised_on",
                          "due_on", "status", "done_on", "closed_on", "verify_count", "last_verify", "escalated", "escalated_on", "verified_visit_ref", "escalated_to", "assigned_code"],
          [[a["ref"], a["centre"], a["visit"], a["rule"], a["finding"], a["category"], a["owner_role"], a["coach"], iso(a["raised"]), iso(a["due"]),
            a["status"], iso(a["done"]), iso(a["closed"]), a["verify_count"], a["last_verify"], "Yes" if a["escalated"] else "No", iso(a["escalated_on"]),
            a["verified_visit"], a["escalated_to"], a["assigned"]] for a in actions])
    write("outcomes.csv", ["centre_code", "month", "enrolled_tadika", "enrolled_taska", "capacity_tadika", "capacity_taska", "new_enrolments",
                           "withdrawals", "attendance_rate", "parent_pulse", "pulse_responses", "fee_collection_rate"],
          [[o["centre"], iso(o["month"]), o["enrolled"], o["enrolled_taska"], o["cap"], o["cap_taska"], o["new"], o["withdrawn"], o["attendance"],
            o["pulse"], o["responses"], o["fees"]] for o in outcomes])

    oracle = facts(centres, plans, visits, actions, outcomes)
    json.dump(oracle, open(os.path.join(out, "oracle.json"), "w", encoding="utf-8"), indent=1)
    json.dump({"seed": SEED, "anchor": ANCHOR.isoformat(), "files": {k: {"rows": v[0], "sha1": v[1]} for k, v in files.items()}},
              open(os.path.join(out, "MANIFEST.json"), "w", encoding="utf-8"), indent=1)
    for k, v in files.items():
        print("%-18s %6d rows  sha1 %s" % (k, v[0], v[1][:12]))
    print(json.dumps(oracle["headline"], indent=1))
    print("VERDICT GEN_OK")


def facts(centres, plans, visits, actions, outcomes):
    """Control totals and headline answers, recounted straight from the generated rows (the oracle for gold and the model)."""
    due = [p for p in plans if p["date"] <= ANCHOR]
    done = sum(p["status"] == "Done" for p in due)
    missed = sum(p["status"] == "Missed" for p in due)
    by_c = {}
    for v in sorted(visits, key=lambda v: (v["date"], v["checkin"])):
        by_c.setdefault(v["centre"], []).append(v["score"])
    his = {c.code: health_index(list(reversed(by_c.get(c.code, [])))) for c in centres}
    tiers = {}
    for c in centres:
        tiers[tier(his[c.code])] = tiers.get(tier(his[c.code]), 0) + 1
    rated = [h for h in his.values() if h is not None]
    open_a = [a for a in actions if a["status"] == "Open"]
    overdue = [a for a in open_a if a["due"] < ANCHOR]
    awaiting = [a for a in actions if a["status"] == "Awaiting check"]
    fixed = [a for a in actions if a["status"] == "Fixed"]
    days = [(a["closed"] - a["raised"]).days for a in fixed]
    window = [a for a in fixed if a["closed"] <= ANCHOR - D(90)]
    held = [a for a in window if not any(b["centre"] == a["centre"] and b["finding"] == a["finding"] and a["closed"] < b["raised"] <= a["closed"] + D(90)
                                         for b in actions)]
    didnt = {}
    for v in visits:
        for f in [x for x in v["didnt"].split(", ") if x]:
            didnt[f] = didnt.get(f, 0) + 1
    h1 = {}
    for v in visits:
        h1[v["help1"]] = h1.get(v["help1"], 0) + 1
    nov26 = sum(o["enrolled"] for o in outcomes if o["month"] == dt.date(2026, 11, 1))
    nov25 = sum(o["enrolled"] for o in outcomes if o["month"] == dt.date(2025, 11, 1))
    jf = [his[c.code] for c in centres if c.johor_slip and his[c.code] is not None]
    other = [his[c.code] for c in centres if not c.johor_slip and his[c.code] is not None]
    kv_q3 = [p for p in due if p["centre"].startswith("SR-KV") and dt.date(2025, 7, 1) <= p["date"] <= dt.date(2025, 9, 30)]
    headline = {
        "anchor": ANCHOR.isoformat(), "centres": len(centres), "company_owned": sum(c.ownership == "Company-owned" for c in centres),
        "with_taska": sum(c.taska for c in centres), "plans_due": len(due), "plans_done": done, "plans_missed": missed,
        "coverage_pct": r1(100.0 * done / (done + missed)), "visits": len(visits), "unplanned_visits": sum(v["plan"] is None for v in visits),
        "visits_2026": sum(v["date"].year == 2026 for v in visits), "avg_health_index": r1(sum(rated) / len(rated)), "tiers": tiers,
        "actions": len(actions), "actions_open": len(open_a), "actions_awaiting_check": len(awaiting), "actions_overdue": len(overdue), "actions_escalated_open": sum(a["escalated"] for a in open_a), "actions_escalated_all": sum(a["escalated"] for a in actions),
        "actions_fixed": len(fixed), "avg_days_to_fix": r1(sum(days) / len(days)), "fix_held_pct": r1(100.0 * len(held) / len(window)),
        "fix_held_base": len(window), "top_didnt": max(didnt, key=didnt.get), "top_didnt_count": max(didnt.values()),
        "top_help_rank1": max(h1, key=h1.get), "top_help_rank1_count": max(h1.values()),
        "enrolled_nov_2026": nov26, "enrolled_nov_2025": nov25, "johor_franchised_hi": r1(sum(jf) / len(jf)), "other_hi": r1(sum(other) / len(other)),
        "kv_q3_2025_coverage_pct": r1(100.0 * sum(p["status"] == "Done" for p in kv_q3) / len(kv_q3)),
        "plans_planned_after_anchor": sum(p["status"] == "Planned" for p in plans),
    }
    return {"headline": headline, "health_index_by_centre": {k: r1(v) for k, v in his.items()}, "didnt_counts": didnt, "help1_counts": h1}


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "out"))
