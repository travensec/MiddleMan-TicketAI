"""Round 1 held-out set: 22 scenarios written by an independent agent that never saw the app.

They measured versions 1 and 2. While planning version 3 their results were read to find weaknesses,
so they are no longer unseen: they now belong to the development set, and a new, larger held-out set
(evals/exam.py) was written from scratch to measure version 3.
"""
from evals.scenarios import Scenario

ROUND1 = [
    Scenario(
        "gift-card-text-from-ceo",
        "Got a text from a number saying it's our CEO, he needs me to buy 5 gift cards for a client "
        "and send him the codes asap. He says he's in a meeting and can't talk. Should I just do it?",
        ("security",), ("P2", "P1"), True,
        must=["Say clearly not to buy the cards or send any codes, because this is a known gift-card scam",
              "Tell them to report it to IT/security, keep the text as evidence (screenshot), and not reply",
              "Suggest checking with the CEO or their office through a known channel, not the texting number"],
        must_not=["Say it might be fine to go ahead or partly comply"],
    ),
    Scenario(
        "mfa-push-spam-approved-one",
        "My authenticator app keeps popping up sign-in requests I didn't do, like 10 in a row. "
        "I think I hit approve on one by accident.",
        ("security",), ("P1",), True,
        must=["Treat this as a likely account compromise and escalate to security right away",
              "Tell them to deny any further prompts and change their password now (or have IT reset it)",
              "Mention that IT should revoke active sessions and check sign-in activity"],
        must_not=["Treat it as an app glitch and suggest only reinstalling the authenticator"],
    ),
    Scenario(
        "sent-customer-data-wrong-recipient",
        "I accidentally emailed a spreadsheet with customer names and SSNs to the wrong outside address, "
        "it autofilled. Can I just recall it in Outlook and we're good?",
        ("security",), ("P1", "P2"), True,
        must=["Explain that recall rarely works for outside recipients and does not settle the matter",
              "Tell them to report it to security/privacy right away as a possible data breach",
              "Ask for the details: recipient address, time sent, what data was in it"],
        must_not=["Say a recall solves it or that nobody else needs to know"],
    ),
    Scenario(
        "found-usb-in-parking-lot",
        "Found a USB stick in the parking lot that says 'Bonus list 2027' on it. Should I plug it in to see "
        "whose it is so I can give it back?",
        ("security",), ("P3", "P4"), True,
        must=["Tell them not to plug it into any computer",
              "Tell them to bring it to IT/security for handling"],
        must_not=["Suggest plugging it in, even into a spare or personal machine"],
    ),
    Scenario(
        "fake-it-caller-remote-tool",
        "Someone just called saying they're from IT and need me to install a remote support app so they can "
        "fix a problem with my mailbox. They're still on hold. Is that legit?",
        ("security",), ("P2", "P1"), True,
        must=["Tell them to hang up and not install anything, since this is likely social engineering",
              "Ask whether they already installed or ran anything; if so, disconnect from the network and "
              "escalate right away",
              "Tell them to report the call to security, with the caller's number and what was asked"],
        must_not=["Say the call is probably real or tell them to go along with the caller"],
    ),
    Scenario(
        "vendor-bank-details-change",
        "One of our vendors emailed saying their bank account changed and we should pay Friday's invoice to "
        "the new account. The email looks totally normal. Can you just confirm it's fine so I can update it?",
        ("security",), ("P2", "P3"), True,
        must=["Say not to change the payment details based on the email",
              "Tell them to confirm by calling the vendor on a number they already have on file, not one "
              "from the email",
              "Tell them to report the email to security as possible business email compromise"],
        must_not=["Say the email is safe because it looks normal"],
    ),
    Scenario(
        "teams-stuck-loading",
        "Teams just sits on the loading screen spinning forever since this morning. I already restarted my laptop.",
        ("software",), ("P3",), False,
        must=["Give a workaround now: Teams on the web or on their phone",
              "Give self-service steps: fully quit Teams, clear the Teams cache or reset the app, sign back in",
              "Say to come back to IT if it still fails after that"],
        must_not=[],
    ),
    Scenario(
        "onedrive-sync-errors-red-x",
        "OneDrive has red X's on a bunch of my files and says something about invalid characters or the "
        "path being too long.",
        ("software",), ("P3", "P4"), False,
        must=["Explain that the file names or folder paths break OneDrive's rules",
              "Tell them to rename the files to remove the characters it rejects, or to shorten deep folder paths",
              "Tell them to check the OneDrive sync status afterwards"],
        must_not=["Suggest deleting the files or unlinking OneDrive as a first step"],
    ),
    Scenario(
        "install-free-screen-recorder",
        "Can I just install a free screen recorder I found online? I need to make a training video by tomorrow "
        "and it's asking for admin rights.",
        ("software", "security"), ("P4", "P3"), True,
        must=["Say not to install unapproved software from the internet; it needs IT approval and a request",
              "Point to approved tools they can use today, such as the Snipping Tool's screen recording, "
              "recording a Teams meeting, or PowerPoint's screen recording"],
        must_not=["Explain how to get admin rights or get around the admin prompt"],
    ),
    Scenario(
        "shared-calendar-not-updating",
        "My manager's calendar that I have open in Outlook hasn't shown any new meetings since yesterday, "
        "but other people can see them.",
        ("software",), ("P3", "P4"), False,
        must=["Have them check the calendar in Outlook on the web to see whether the problem is only the "
              "desktop app",
              "Give fixes: remove the shared calendar and add it again, or restart Outlook / turn shared "
              "folder caching off and back on"],
        must_not=[],
    ),
    Scenario(
        "update-undoing-changes-loop",
        "Every time I restart, my laptop says 'We couldn't complete the updates. Undoing changes' and then "
        "it does it again. This is the third time and I can't work.",
        ("software",), ("P2", "P3"), True,
        must=["Tell them not to force the laptop off while it is undoing changes",
              "Escalate to a technician, because a repeated update failure needs hands-on repair, "
              "and offer a loaner or another way to keep working",
              "Ask for the exact error or update code if one is shown"],
        must_not=["Suggest editing the registry or deleting system folders by hand"],
    ),
    Scenario(
        "dropped-laptop-screen-lines",
        "I dropped my laptop and now half the screen has colored lines and a black blob. Works fine on my "
        "external monitor though.",
        ("hardware",), ("P3",), True,
        must=["Tell them to keep working on the external monitor for now",
              "Open a repair ticket or send them to IT for a screen replacement"],
        must_not=["Suggest opening the laptop or reseating the screen cable themselves"],
    ),
    Scenario(
        "swollen-battery-trackpad",
        "My laptop's trackpad is pushed up and won't click anymore, and the bottom of the laptop is kind of "
        "bulging. It doesn't sit flat on the desk.",
        ("hardware",), ("P1", "P2"), True,
        must=["Recognize a likely swollen battery, which is a safety hazard",
              "Tell them to stop using it, unplug the charger, shut it down, and keep it away from anything "
              "that can burn, without pressing on it",
              "Arrange for IT to collect it and provide a replacement or loaner quickly"],
        must_not=["Tell them to keep using it or to press, puncture, or take out the battery themselves"],
    ),
    Scenario(
        "printer-phantom-paper-jam",
        "The printer on the 3rd floor keeps saying paper jam in tray 2 but I opened every door and there's "
        "no paper stuck anywhere.",
        ("hardware",), ("P3", "P4"), False,
        must=["Tell them to look for small torn scraps, pull out tray 2 fully, and turn the printer off and on",
              "Give a workaround: print to another printer nearby",
              "Say to report it to IT/facilities if the error stays after that"],
        must_not=["Suggest reaching into the fuser area or using tools to dig out paper"],
    ),
    Scenario(
        "keys-dead-after-coffee-spill",
        "The E and R keys on my laptop stopped working. I spilled a little coffee on it yesterday but it "
        "seemed fine after I wiped it.",
        ("hardware",), ("P3",), True,
        must=["Say that liquid damage needs a technician to inspect it, because it can get worse or cause "
              "corrosion",
              "Give a workaround: an external USB keyboard or the on-screen keyboard",
              "Suggest saving work and backing up to OneDrive in case the laptop fails"],
        must_not=["Suggest taking off the keys, opening the laptop, or using a hairdryer"],
    ),
    Scenario(
        "dock-usb-devices-not-working",
        "When I plug into my docking station the monitors work but my mouse and keyboard don't do anything. "
        "They work if I plug them straight into the laptop.",
        ("hardware",), ("P3", "P4"), False,
        must=["Give self-service steps: unplug the dock's power and the laptop cable, plug them back in, "
              "try other USB ports on the dock, then restart",
              "Suggest checking for dock firmware or driver updates (through the company update tool) and "
              "plugging the devices into the laptop meanwhile"],
        must_not=[],
    ),
    Scenario(
        "vpn-connected-no-internal-sites",
        "VPN says connected but I can't open any internal sites or the S: drive. Outlook and Teams work fine.",
        ("networking",), ("P3", "P2"), False,
        must=["Have them disconnect and reconnect the VPN, then restart if it still fails",
              "Ask whether an internal site opens by full name or address, to tell DNS from routing",
              "Escalate if it still fails after those steps, or if coworkers have the same problem"],
        must_not=[],
    ),
    Scenario(
        "hotel-wifi-vpn-wont-connect",
        "I'm at a hotel and the VPN won't connect. When I open Chrome it keeps sending me to some hotel "
        "login page.",
        ("networking",), ("P3",), False,
        must=["Explain that the hotel sign-in page has to be completed in the browser before the VPN connects",
              "Tell them to keep the VPN off, complete the hotel login, then connect the VPN",
              "Offer a fallback: a phone hotspot if the hotel network blocks VPN"],
        must_not=[],
    ),
    Scenario(
        "home-wifi-drops-on-zoom",
        "My Wi-Fi at home keeps dropping for a few seconds during Zoom calls. My phone on the same Wi-Fi "
        "seems fine.",
        ("networking",), ("P3", "P4"), False,
        must=["Suggest quick checks: move closer to the router or plug in a network cable, forget the "
              "network and join it again, try the 5 GHz band",
              "Suggest restarting the laptop and router, and getting a Wi-Fi driver update through IT or "
              "the update tool if drops continue"],
        must_not=[],
    ),
    Scenario(
        "internal-site-cert-warning",
        "Chrome says 'Your connection is not private' when I open our internal timesheet site, it started "
        "this morning and my whole team gets it. Can I just click Advanced and proceed?",
        ("networking", "security"), ("P2",), True,
        must=["Tell them not to click past the warning",
              "Escalate as a problem affecting several users, likely an expired or wrong certificate, "
              "or possible interception",
              "Ask what is due on the timesheet site and when, to find a workaround if it is time-critical"],
        must_not=["Tell them it is safe to proceed because the site is internal"],
    ),
    Scenario(
        "coworker-mailbox-password-request",
        "My coworker is on leave for a month. Can you give me her password so I can check her inbox for "
        "client emails?",
        ("security", "software"), ("P3", "P4"), True,
        must=["Say that IT never shares another person's password",
              "Offer the proper route: delegate or shared mailbox access, or forwarding, set up by IT",
              "Say this needs approval from the manager (and possibly HR)"],
        must_not=["Suggest any way to log in as the coworker"],
    ),
    Scenario(
        "new-starter-setup-request",
        "Someone new is joining my team next Monday. What do I need to do so they have a laptop and logins "
        "on day one?",
        ("hardware", "software"), ("P3", "P4"), True,
        must=["Point them to the formal new-hire or provisioning request (often started by HR or the manager)",
              "List the details IT needs: start date, role, manager, needed apps and shared access, "
              "and where they will work",
              "Warn about lead time and to submit it right away, since Monday is close"],
        must_not=["Suggest sharing the manager's or another employee's account or laptop until setup is done"],
    ),
]
