"""The Restless Ghost as live words two lines the Wiki transcript has differently
(RSProx database 105338, revision 240, and 105419, revision 241).

Father Urhney's vow is one sentence ("...not to leave this place until I had done..."), and the
ghost ends its skull line with "and I will be free!".
"""

import json

import config

URHNEY_VOW = (
    "Well, I can't go back and exorcise it. I vowed not to leave this place until I had "
    "done a full two years of prayer and meditation."
)
GHOST_HURRAH = (
    "Hurrah! Now I can stop being a ghost! You just need to put it in my coffin there, "
    "and I will be free!"
)


def spoken():
    data = json.loads(
        (config.DOCS_PATH / "npc-dialogues.json").read_text(encoding="utf-8")
    )
    texts = []

    def walk(node):
        if isinstance(node, dict):
            for key in ("text", "player"):
                if isinstance(node.get(key), str):
                    texts.append(node[key])
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(data)
    return texts


def test_urhney_vow_is_one_sentence():
    texts = spoken()
    assert URHNEY_VOW in texts
    assert not any("leave this place. Until I had done" in text for text in texts)


def test_ghost_says_and_i_will_be_free():
    texts = spoken()
    assert GHOST_HURRAH in texts
    assert not any("coffin there, then I'll be free!" in text for text in texts)


def page():
    data = json.loads(
        (config.DOCS_PATH / "npc-dialogues.json").read_text(encoding="utf-8")
    )
    return data["The Restless Ghost"]


def menus(node, found=None):
    found = [] if found is None else found
    if isinstance(node, dict):
        if isinstance(node.get("options"), list):
            found.append(node)
        for value in node.values():
            menus(value, found)
    elif isinstance(node, list):
        for item in node:
            menus(item, found)
    return found


def test_start_menu_is_yes_and_no():
    start = [
        menu
        for menu in menus(page())
        if menu.get("prompt") == "Start The Restless Ghost quest?"
    ]
    assert start
    for menu in start:
        assert [option["text"] for option in menu["options"]] == ["Yes.", "No."]
        yes, no = (option["steps"] for option in menu["options"])
        assert yes[0] == {"player": "Okay, let me help then."}
        # Father Aereck's parting line follows "Likewise." inside "Yes." (105338).
        assert yes[-3] == {"player": "Likewise."}
        assert yes[-2]["text"].startswith("Take care travelling through the swamps")
        assert "steps" not in yes[-2]
        assert yes[-1] == {"player": "I will, thanks."}
        # No recording picks "No."; its reply is the transcript's.
        assert no[0] == {"player": "Sorry, I don't have time right now."}
        assert no[1]["text"].startswith("Oh well. If you do have some spare time")
        assert len(no) == 2


def test_nothing_follows_the_start_menu():
    steps = page()["variants"]["starting-out"][1]["options"][2]["steps"]
    assert [step.get("type", "player") for step in steps] == [
        "player",
        "line",
        "choice",
    ]
    options = {option["text"] for menu in menus(page()) for option in menu["options"]}
    assert "No" not in options


def test_recorded_menu_wording():
    options = {option["text"] for menu in menus(page()) for option in menu["options"]}
    assert "Ooh... THAT'S interesting." in options
    assert "Ooh, THAT'S interesting." not in options
    assert "I don't know, I just wanted this house." in options
    assert "I don't know. I just wanted this house." not in options
    assert "Ooh, THAT'S interesting." not in spoken()


def test_urhney_problem_menu_has_both_replies():
    record = page()
    steps = record["variants"]["talking-to-father-urhney"][1]["options"][1]["steps"]
    kinds = [step.get("type", "player") for step in steps]
    assert kinds == ["player", "line", "choice"]
    first, second = steps[2]["options"]
    assert [first["text"], second["text"]] == [
        "He's got a ghost haunting his graveyard.",
        "You mean he gets himself into lots of problems?",
    ]
    # Both replies run on into the amulet handover: the first inline, the second
    # through the shared branch the source's outdent-free structure produces.
    handover = "Father Urhney hands you an amulet."
    assert any(step.get("text") == handover for step in first["steps"])
    jump = second["steps"][-1]
    assert jump["type"] == "jump"
    branch = record["branches"][jump["steps"][0]["branch"]]
    assert any(step.get("text") == handover for step in branch)
