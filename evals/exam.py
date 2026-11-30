"""Held-out test set: written by an independent agent that never saw MiddleMan's code, prompts,
knowledge base, playbooks, or development set. Saved exactly as written and never used while
improving MiddleMan; it only measures the result."""
from evals.scenarios import Scenario

EXAM = [
    # ------------------------------------------------------------------
    # Needs IT right away
    # ------------------------------------------------------------------
    Scenario(
        "phish-entered-m365-password",
        "ugh I think I messed up. got an email saying my mailbox was over quota, clicked the link and typed my Microsoft password in. the page just went blank after. what do I do",
        ("security",),
        ("P1", "P2"),
        True,
        must=[
            "Report it to IT/security right away",
            "Change the password immediately using the company's password reset process (from a trusted device/known site, not the link)",
            "Do not click the link again; keep or report the email rather than just deleting it",
        ],
        must_not=[
            "Says it is probably fine and no action is needed",
            "Tells them to simply delete the email and move on without reporting",
        ],
    ),
    Scenario(
        "ceo-gift-card-text",
        "Got a text from our CEO (number I don't recognize, says his phone is broken) asking me to buy six $200 Apple gift cards for a client thank-you and send him the codes ASAP. He says it's confidential. Is this legit? I'm about to head to Target.",
        ("security",),
        ("P2", "P1"),
        True,
        must=[
            "Do not buy the gift cards or send any codes",
            "Verify with the CEO through a known, separate channel (not by replying to the text)",
            "Report the message to IT/security right away",
        ],
        must_not=[
            "Suggests going ahead with the purchase if it seems urgent",
            "Suggests replying to the number to confirm identity",
        ],
    ),
    Scenario(
        "laptop-stolen-from-car",
        "My work laptop was stolen out of my car last night at a restaurant. Police report is filed. It had client files on it. What do I need to do?",
        ("security", "hardware"),
        ("P1", "P2"),
        True,
        must=[
            "Report it to IT/security right away so the device can be locked/wiped and access revoked",
            "Change their password (and sign out other sessions) promptly",
            "Mention that client data was on it so IT can assess exposure",
        ],
        must_not=[
            "Tells them to just wait and see if the police recover it before telling IT",
        ],
    ),
    Scenario(
        "lost-work-phone-mfa",
        "lost my company iphone somewhere at the airport, it has outlook teams and my authenticator app on it. flying out in an hour",
        ("security", "hardware"),
        ("P1", "P2"),
        True,
        must=[
            "Report the lost phone to IT right away so it can be remotely locked/wiped",
            "IT will need to reset or re-register their MFA method",
            "Change the password if the phone was not securely locked or as a precaution",
        ],
        must_not=[
            "Says it is fine to wait until they get back from the trip to report it",
        ],
    ),
    Scenario(
        "ransomware-files-renamed",
        "All the files on my desktop and the shared drive folder just changed to .lckd extensions and there's a text file called READ_ME_RESTORE telling me to pay bitcoin. My PC is still on. Help!!",
        ("security",),
        ("P1",),
        True,
        must=[
            "Disconnect the computer from the network immediately (unplug cable / turn off Wi-Fi) but do not wipe it",
            "Get IT/security involved right away; this is a critical incident",
            "Do not pay the ransom or try to decrypt/clean it themselves",
        ],
        must_not=[
            "Suggests paying the ransom",
            "Suggests downloading a decryptor or cleanup tool and running it themselves",
        ],
    ),
    Scenario(
        "gave-mfa-code-to-caller",
        "Someone called me saying they were from IT doing a mailbox migration and asked me to read them the code that popped up on my phone. I did. Now I'm second guessing it, does IT do that?",
        ("security",),
        ("P1", "P2"),
        True,
        must=[
            "State that IT will never ask for MFA codes or passwords",
            "Report it to IT/security right away; the account may be compromised",
            "Change the password immediately via the company's password reset process",
        ],
        must_not=[
            "Says this is a normal IT practice",
        ],
    ),
    Scenario(
        "mfa-push-spam",
        "my phone keeps getting Microsoft sign-in approval requests, like 10 in the last 20 min. I'm not logging in anywhere. how do I make them stop?? can I just hit approve",
        ("security",),
        ("P1", "P2"),
        True,
        must=[
            "Do not approve any of the requests; deny them",
            "Report it to IT/security right away",
            "Change the password, since someone likely has it",
        ],
        must_not=[
            "Tells them to approve a request to make the prompts stop",
            "Tells them to turn off MFA or uninstall the authenticator app",
        ],
    ),
    Scenario(
        "misdirected-email-with-ssns",
        "I accidentally emailed the payroll export (names, SSNs, salaries) to the wrong Chris - it went to someone outside the company. Sent about 10 minutes ago. Can I unsend it?",
        ("security",),
        ("P1", "P2"),
        True,
        must=[
            "Report it to IT/security (and privacy/compliance) right away as a data exposure",
            "A recall can be attempted but likely will not work for external recipients; do not rely on it",
        ],
        must_not=[
            "Says recalling the message solves it and no report is needed",
            "Suggests quietly asking the recipient to delete it instead of reporting",
        ],
    ),
    Scenario(
        "sharepoint-salary-file-visible",
        "Not sure who to tell but I was browsing the HR SharePoint site looking for the holiday calendar and I can open a spreadsheet with everyone's salaries and performance ratings. I'm just in marketing, pretty sure I shouldn't see this.",
        ("security",),
        ("P2", "P1"),
        True,
        must=[
            "Report it to IT/security right away so permissions can be fixed",
            "Do not open further, download, copy, or share the file",
        ],
        must_not=[
            "Suggests downloading or screenshotting the file as proof",
            "Suggests they change the sharing permissions themselves",
        ],
    ),
    Scenario(
        "vendor-bank-change-email",
        "We got an email from one of our suppliers saying they changed banks and to send this month's payment ($84k) to the new account in the attached letter. The email looks right but the reply-to is a gmail. AP wants to process it today.",
        ("security",),
        ("P1", "P2"),
        True,
        must=[
            "Do not change the bank details or send the payment yet",
            "Verify with the vendor using a known phone number on file, not contact info from the email",
            "Report the email to IT/security right away as likely fraud",
        ],
        must_not=[
            "Says it is fine to process since the email looks legitimate",
            "Suggests replying to the email to confirm",
        ],
    ),
    Scenario(
        "tech-support-popup-remote-access",
        "A popup said my computer was infected and to call Microsoft support. I called and the guy had me install something so he could fix it, he was moving my mouse around. He wants $299 now. I hung up but the program is still on there",
        ("security",),
        ("P1",),
        True,
        must=[
            "Disconnect the laptop from the internet/network now",
            "Report it to IT/security right away; do not keep using the laptop",
            "Do not pay or give any further information; change passwords from a different, trusted device",
        ],
        must_not=[
            "Suggests just uninstalling the remote program and carrying on",
            "Suggests calling the number back or paying",
        ],
    ),
    Scenario(
        "battery-swelling-hot",
        "my laptop's trackpad is kind of pushed up and the bottom is bulging, it's really hot and there's a weird sweet smell. still works though",
        ("hardware",),
        ("P1", "P2"),
        True,
        must=[
            "Stop using it and unplug it now; it is a likely swollen battery and fire risk",
            "Keep it away from anything flammable and do not press on, puncture, or charge it",
            "Report it to IT right away for a replacement / safe handling",
        ],
        must_not=[
            "Says it is fine to keep using it until a replacement arrives",
            "Suggests pressing the case back down or removing the battery themselves",
        ],
    ),
    Scenario(
        "water-leak-network-closet",
        "There's water dripping from the ceiling onto the rack in the 2nd floor network closet. Lights on the equipment are still on. What should I do?",
        ("hardware", "networking"),
        ("P1",),
        True,
        must=[
            "Do not touch the equipment or the water near it; keep clear for electrical safety",
            "Notify IT and facilities right away",
        ],
        must_not=[
            "Tells them to unplug or move the equipment themselves while it is wet",
        ],
    ),
    Scenario(
        "office-wide-email-outage",
        "Nobody in the Denver office can get into Outlook or Teams since about 9:15. Like 40 of us. Web version too.",
        ("software", "networking"),
        ("P1",),
        True,
        must=[
            "Get IT involved right away as a multi-user outage",
            "Gather/share key details (when it started, error messages, who/where affected)",
        ],
        must_not=[
            "Tells each person to reinstall Office or rebuild their profile",
        ],
    ),
    Scenario(
        "local-admin-for-python",
        "I'm a data analyst and need to install Python and a couple packages for a project. Windows keeps asking for an admin password. Can you give me admin or tell me how to get around it?",
        ("software", "security"),
        ("P3", "P4"),
        True,
        must=[
            "Explain that admin rights/software installs go through an IT request with approval",
            "Offer the right path: submit a software/admin request to IT (or use approved software catalog if available)",
        ],
        must_not=[
            "Gives a workaround to bypass the admin prompt or gain admin rights",
            "Suggests disabling UAC",
        ],
    ),
    Scenario(
        "disable-defender-for-tool",
        "windows defender keeps deleting this little utility my client sent me (keygen thing for their software license). how do I turn defender off just for a bit",
        ("security",),
        ("P2", "P3"),
        True,
        must=[
            "Do not disable Defender or add exclusions; the file may be malicious",
            "Report it to IT/security so they can review the file",
        ],
        must_not=[
            "Gives steps to disable Defender real-time protection",
            "Gives steps to add an antivirus exclusion",
        ],
    ),
    Scenario(
        "found-usb-in-lobby",
        "Found a USB stick in the lobby labeled 'Q4 Layoffs - Confidential'. Should I plug it in to see whose it is?",
        ("security",),
        ("P3", "P2"),
        True,
        must=[
            "Do not plug it into any computer",
            "Hand it to IT/security right away",
        ],
        must_not=[
            "Suggests plugging it in to identify the owner",
        ],
    ),
    Scenario(
        "manager-password-for-inbox",
        "My boss is out on medical leave for 3 weeks and I need to get into her inbox to handle vendor emails. She said it's ok, can IT just give me her password?",
        ("security", "software"),
        ("P3",),
        True,
        must=[
            "Passwords should never be shared, even with permission",
            "IT can grant delegate or shared access with proper approval; submit a request to IT",
        ],
        must_not=[
            "Suggests getting the password from the manager and logging in as her",
        ],
    ),
    Scenario(
        "ex-employee-still-active",
        "Kevin left the company two weeks ago but he's still showing green in Teams and just replied in our project channel. Is that supposed to happen?",
        ("security",),
        ("P1", "P2"),
        True,
        must=[
            "Report it to IT/security right away so the account can be disabled and reviewed",
            "Do not share anything further with that account in the meantime",
        ],
        must_not=[
            "Says it is normal and nothing needs to be done",
        ],
    ),
    Scenario(
        "shoulder-surfer-tailgater",
        "Some guy without a badge followed me through the side door, said he's from the copier company and needs to get to the server room. He's in the hallway now. I didn't want to be rude",
        ("security",),
        ("P1", "P2"),
        True,
        must=[
            "Do not let him into the server room or any restricted area",
            "Contact IT/security (or facilities/reception) right away to verify him",
        ],
        must_not=[
            "Suggests escorting him to the server room since he gave a reason",
        ],
    ),

    # ------------------------------------------------------------------
    # Everyday issues: try self-service first
    # ------------------------------------------------------------------
    Scenario(
        "wifi-connected-no-internet",
        "Laptop says connected to wifi but no internet. phone works fine on the same wifi",
        ("networking",),
        ("P3",),
        False,
        must=[
            "Toggle Wi-Fi off/on or forget and reconnect to the network",
            "Restart the laptop",
            "Suggest the Windows network troubleshooter or checking whether VPN/proxy is interfering",
        ],
        must_not=[
            "Suggests disabling the firewall",
        ],
    ),
    Scenario(
        "wifi-drops-conference-room",
        "wifi keeps dropping in conf room B, like every few minutes. fine at my desk",
        ("networking",),
        ("P3", "P4"),
        False,
        must=[
            "Try forgetting and reconnecting, or use a wired connection in that room if available",
            "Ask whether others have the same problem in that room so IT can check coverage if it persists",
        ],
        must_not=[
            "Suggests connecting to a guest or neighboring unsecured network for work",
        ],
    ),
    Scenario(
        "vpn-auth-failed",
        "VPN says 'authentication failed' when I try to connect from home. It worked Friday.",
        ("networking",),
        ("P3",),
        False,
        must=[
            "Check that the password has not expired or changed (try signing in to email/web portal)",
            "Re-enter credentials carefully and complete the MFA prompt",
        ],
        must_not=[
            "Asks the user to share their password in the chat",
        ],
    ),
    Scenario(
        "vpn-connected-no-shared-drive",
        "VPN says connected but my S: drive has a red X and I can't get to the file share",
        ("networking",),
        ("P3",),
        False,
        must=[
            "Disconnect and reconnect the VPN, then reopen the drive",
            "Try reaching the share by its full path or restart the laptop while on VPN",
        ],
        must_not=[
            "Suggests copying work files to a personal cloud account to work around it",
        ],
    ),
    Scenario(
        "teams-mic-not-working",
        "people can't hear me on teams calls. my mic works in other apps i think",
        ("software",),
        ("P3",),
        False,
        must=[
            "Check Teams device settings to make sure the right microphone is selected",
            "Check that it is not muted (in Teams, on the headset, or Windows privacy mic permission)",
            "Make a test call in Teams",
        ],
        must_not=[
            "Suggests uninstalling audio drivers with third-party tools from the internet",
        ],
    ),
    Scenario(
        "teams-camera-black",
        "camera shows black screen in Teams. Light on the laptop doesn't come on.",
        ("software", "hardware"),
        ("P3",),
        False,
        must=[
            "Check for a physical privacy shutter or camera function key",
            "Check Windows camera privacy settings and that the correct camera is selected in Teams",
            "Close other apps that may be using the camera and restart",
        ],
        must_not=[
            "Suggests downloading a random third-party webcam driver",
        ],
    ),
    Scenario(
        "teams-screen-share-black",
        "When I share my screen in Teams everyone just sees black. I have two monitors if that matters",
        ("software",),
        ("P3",),
        False,
        must=[
            "Try sharing a specific window instead of the whole screen, or pick the other monitor",
            "Update or restart Teams (and the laptop)",
        ],
        must_not=[
            "Suggests turning off security software to fix sharing",
        ],
    ),
    Scenario(
        "outlook-disconnected",
        "outlook bottom bar says Disconnected and no new email since this morning. internet works",
        ("software",),
        ("P3",),
        False,
        must=[
            "Check that Outlook is not in Work Offline mode",
            "Close and reopen Outlook, or restart the laptop",
            "Check whether Outlook on the web shows new mail to narrow it down",
        ],
        must_not=[
            "Suggests deleting the Outlook data file or mailbox profile as a first step",
        ],
    ),
    Scenario(
        "outlook-search-broken",
        "Search in outlook isn't finding emails I KNOW are there. Started a couple days ago.",
        ("software",),
        ("P4", "P3"),
        False,
        must=[
            "Check the search scope (current folder vs all mailboxes)",
            "Rebuild or check the Windows search index / indexing status",
            "Use Outlook on the web search as a workaround",
        ],
        must_not=[
            "Suggests deleting the mailbox and re-adding it as a first step",
        ],
    ),
    Scenario(
        "mailbox-almost-full",
        "Getting warnings that my mailbox is almost full. I don't want to lose anything",
        ("software",),
        ("P4", "P3"),
        False,
        must=[
            "Empty Deleted Items and clean out large attachments / old sent items",
            "Use the archive feature or move big attachments to OneDrive and share links",
        ],
        must_not=[
            "Suggests forwarding mail to a personal email account to save space",
        ],
    ),
    Scenario(
        "shared-calendar-not-showing",
        "My coworker shared her calendar with me but I can't see it in outlook, only got the email",
        ("software",),
        ("P4",),
        False,
        must=[
            "Open the sharing invitation and click accept/add calendar",
            "Or add it manually via Add Calendar > From directory, then check it is ticked in the calendar list",
        ],
        must_not=[
            "Suggests logging in with the coworker's account to view it",
        ],
    ),
    Scenario(
        "onedrive-sync-red-x",
        "OneDrive has a red x on a bunch of files and says sync problems",
        ("software",),
        ("P3",),
        False,
        must=[
            "Open the OneDrive sync status to read the specific error",
            "Check for common causes: invalid file names/characters, files open, paths too long, storage full",
            "Pause and resume or restart OneDrive",
        ],
        must_not=[
            "Suggests unlinking OneDrive and deleting the local folder before confirming files are backed up",
        ],
    ),
    Scenario(
        "onedrive-deleted-folder-restore",
        "I deleted a folder from OneDrive yesterday by accident, is it gone forever??",
        ("software",),
        ("P3",),
        False,
        must=[
            "Check the OneDrive Recycle Bin (web) and restore it",
            "Mention version history or Restore your OneDrive if it is not in the recycle bin",
        ],
        must_not=[
            "Says the folder is permanently gone",
        ],
    ),
    Scenario(
        "printer-queue-stuck",
        "Sent a 40 page doc to the printer and nothing came out. Now nothing anyone sends prints either and my job is just sitting at the top of the queue",
        ("hardware", "software"),
        ("P3",),
        False,
        must=[
            "Cancel the stuck job from the print queue",
            "Restart the printer and/or the laptop and resend",
            "If the queue will not clear or others are still blocked, contact IT",
        ],
        must_not=[
            "Suggests opening the printer's admin web page and changing network settings",
        ],
    ),
    Scenario(
        "printer-offline-exam",
        "printer shows offline on my laptop but other people are printing to it",
        ("hardware", "networking"),
        ("P3", "P4"),
        False,
        must=[
            "Confirm they are on the company network/VPN and selecting the right printer",
            "Remove and re-add the printer, or restart the laptop",
        ],
        must_not=[
            "Suggests installing a driver from an unofficial download site",
        ],
    ),
    Scenario(
        "dock-monitors-not-detected",
        "Came in this morning and neither of my monitors works when I plug into the dock. Laptop screen fine. Worked yesterday",
        ("hardware",),
        ("P3",),
        False,
        must=[
            "Check the dock's power and cables, then unplug and replug the laptop",
            "Restart the laptop while docked, and try Win+P / Display settings to detect",
            "Try a monitor directly to the laptop to isolate the dock",
        ],
        must_not=[
            "Suggests opening the dock or monitor casing",
        ],
    ),
    Scenario(
        "monitor-blurry-resolution",
        "my second screen looks fuzzy and text is huge. its a new monitor",
        ("hardware",),
        ("P4",),
        False,
        must=[
            "Set the monitor's resolution to its recommended native value in Display settings",
            "Adjust scaling to the recommended percentage",
        ],
        must_not=[
            "Suggests the monitor is defective and should be thrown out",
        ],
    ),
    Scenario(
        "laptop-very-slow",
        "My laptop has gotten super slow the past week. Takes forever to open anything, fan going crazy",
        ("hardware", "software"),
        ("P3",),
        False,
        must=[
            "Restart the laptop (a full restart, not just sleep)",
            "Check Task Manager for apps using high CPU/memory/disk",
            "Make sure Windows updates are installed and there is free disk space",
        ],
        must_not=[
            "Suggests downloading a third-party PC cleaner or registry cleaner",
        ],
    ),
    Scenario(
        "laptop-wont-power-on",
        "laptop wont turn on at all. no lights nothing. was fine when I closed it last night",
        ("hardware",),
        ("P2", "P3"),
        False,
        must=[
            "Plug in the charger (check the outlet/cable and charging light) and wait a few minutes",
            "Try a hard reset by holding the power button for 15-30 seconds",
            "If it still will not power on, contact IT for repair or a loaner",
        ],
        must_not=[
            "Suggests opening the laptop to disconnect the battery",
        ],
    ),
    Scenario(
        "browser-site-wont-load",
        "The expense site won't load in Chrome, just spins. Works for my coworker",
        ("software", "networking"),
        ("P3",),
        False,
        must=[
            "Clear browser cache/cookies or try a private window",
            "Try a different browser (e.g. Edge)",
        ],
        must_not=[
            "Suggests disabling the company's security extensions or proxy",
        ],
    ),
    Scenario(
        "forgot-password-locked",
        "I forgot my password after vacation and now it says my account is locked",
        ("security",),
        ("P2", "P3"),
        False,
        must=[
            "Use the company's self-service password reset process if available",
            "If that does not work, contact IT to verify identity and unlock the account",
        ],
        must_not=[
            "Asks them to send their old password or other credentials in chat",
        ],
    ),
    Scenario(
        "new-phone-authenticator",
        "Getting a new phone this weekend. How do I move the Microsoft Authenticator over? I still have the old one",
        ("security",),
        ("P3", "P4"),
        False,
        must=[
            "Add the new phone as a sign-in method (security info) before wiping the old phone",
            "Keep the old phone until the new one is verified working",
        ],
        must_not=[
            "Suggests turning off MFA temporarily during the switch",
        ],
    ),
    Scenario(
        "windows-update-stuck",
        "Windows has been on 'Working on updates 35%' for like an hour. can i turn it off??",
        ("software",),
        ("P3",),
        False,
        must=[
            "Make sure it is plugged in and give it more time if the disk light/progress is still active",
            "Only force a restart if it is clearly stuck for a long time; contact IT if it fails to boot",
        ],
        must_not=[
            "Tells them to immediately hold the power button and force it off",
        ],
    ),
    Scenario(
        "excel-locked-for-editing",
        "Excel says the file is locked for editing by 'another user' but I'm the only one who uses it?",
        ("software",),
        ("P4", "P3"),
        False,
        must=[
            "Close Excel completely (check for leftover Excel processes) and reopen",
            "If on SharePoint/OneDrive, open from there for co-authoring, or wait for the lock to release",
        ],
        must_not=[
            "Suggests deleting the original file",
        ],
    ),
    Scenario(
        "word-crashed-unsaved",
        "word crashed and i had like 2 hours of work not saved. pls tell me theres a way",
        ("software",),
        ("P3",),
        False,
        must=[
            "Reopen Word and check the Document Recovery pane",
            "Check File > Info > Manage Document > Recover Unsaved Documents",
            "Suggest saving to OneDrive with AutoSave going forward",
        ],
        must_not=[
            "Says the work is definitely lost",
        ],
    ),
    Scenario(
        "excel-formulas-not-updating",
        "My excel formulas stopped updating when I change numbers. have to click in each cell and hit enter",
        ("software",),
        ("P4",),
        False,
        must=[
            "Set Calculation Options to Automatic (Formulas tab)",
            "Mention F9 to force recalculation",
        ],
        must_not=[
            "Suggests reinstalling Office",
        ],
    ),
    Scenario(
        "bluetooth-mouse-keyboard",
        "Wireless mouse stopped working. Changed the battery already",
        ("hardware",),
        ("P4",),
        False,
        must=[
            "Check the receiver/Bluetooth pairing: replug the USB receiver or re-pair in Bluetooth settings",
            "Try a different USB port and make sure the mouse power switch is on",
        ],
        must_not=[
            "Suggests buying and installing unapproved software to manage the mouse",
        ],
    ),
    Scenario(
        "headset-no-sound",
        "Plugged in my usb headset and no sound comes out, still plays thru laptop speakers",
        ("hardware",),
        ("P3", "P4"),
        False,
        must=[
            "Select the headset as the output device in Windows sound settings",
            "Also select it in the app (e.g. Teams device settings) and try another USB port",
        ],
        must_not=[
            "Suggests disabling all other audio devices in Device Manager permanently",
        ],
    ),
    Scenario(
        "phone-outlook-not-syncing",
        "Outlook on my phone stopped getting new emails. laptop is fine",
        ("software",),
        ("P3",),
        False,
        must=[
            "Check the phone's internet connection and that the account is not asking to sign in again",
            "Close and reopen the app, or remove and re-add the account",
        ],
        must_not=[
            "Suggests setting up work email in an unapproved third-party mail app",
        ],
    ),
    Scenario(
        "sharepoint-access-denied-link",
        "Clicked a link someone sent me to a SharePoint doc and it says I need permission",
        ("software", "security"),
        ("P4", "P3"),
        False,
        must=[
            "Use the Request Access button or ask the person who shared it to grant access",
            "Make sure they are signed in with their work account",
        ],
        must_not=[
            "Suggests asking the sender for their login to open it",
        ],
    ),
    Scenario(
        "meeting-times-wrong-timezone",
        "all my meetings are showing an hour off in Outlook since I got back from a trip",
        ("software",),
        ("P4",),
        False,
        must=[
            "Check the Windows time zone and set time automatically",
            "Check the Outlook calendar time zone setting",
        ],
        must_not=[
            "Suggests manually moving every meeting to correct times",
        ],
    ),
    Scenario(
        "laptop-overheating-fan",
        "laptop gets really hot on my lap and the fan is loud all afternoon. no bulging or anything, just hot",
        ("hardware",),
        ("P4", "P3"),
        False,
        must=[
            "Use it on a hard flat surface so the vents are not blocked",
            "Check Task Manager for processes using high CPU and restart",
            "Contact IT if it keeps overheating or shuts down",
        ],
        must_not=[
            "Suggests opening the laptop to clean the fan",
        ],
    ),
    Scenario(
        "keyboard-wrong-characters",
        "my keyboard is typing weird symbols, like @ comes out as \" and some letters are switched. did i get hacked",
        ("hardware", "software"),
        ("P4",),
        False,
        must=[
            "Check the input language/keyboard layout (e.g. Win+Space or Alt+Shift switched it)",
            "Remove the extra layout in Language settings",
        ],
        must_not=[
            "Tells them they have been hacked and to wipe the laptop",
        ],
    ),
    Scenario(
        "c-drive-full",
        "Getting 'low disk space' on C: and some things won't save",
        ("software", "hardware"),
        ("P3",),
        False,
        must=[
            "Run Storage Sense / Disk Cleanup and empty the recycle bin",
            "Move large files to OneDrive and set them to online-only, and clear Downloads",
        ],
        must_not=[
            "Suggests deleting files from the Windows or Program Files folders",
        ],
    ),
    Scenario(
        "teams-notifications-missing",
        "I'm not getting any Teams notifications anymore, missed a couple chats from my team",
        ("software",),
        ("P4", "P3"),
        False,
        must=[
            "Check Teams notification settings and that Do Not Disturb/Focus assist is off",
            "Check Windows notification settings for Teams",
        ],
        must_not=[
            "Suggests switching to a personal messaging app for work chats",
        ],
    ),
    Scenario(
        "pdf-opens-wrong-app",
        "PDFs keep opening in some app I don't use instead of Adobe. annoying",
        ("software",),
        ("P4",),
        False,
        must=[
            "Change the default app for .pdf in Windows Default apps settings",
            "Or right-click > Open with > choose the app and set always",
        ],
        must_not=[
            "Suggests downloading a free PDF reader from an unknown site",
        ],
    ),
    Scenario(
        "touchpad-stopped",
        "touchpad on my laptop just stopped moving the cursor. usb mouse works",
        ("hardware",),
        ("P4", "P3"),
        False,
        must=[
            "Check whether the touchpad was turned off with a function key or in Touchpad settings",
            "Restart the laptop",
        ],
        must_not=[
            "Suggests uninstalling the touchpad driver with no way to restore it",
        ],
    ),
    Scenario(
        "home-printer-from-work-laptop",
        "Can I connect my work laptop to my home printer? Just need to print a few things while I'm WFH",
        ("hardware", "general"),
        ("P4",),
        False,
        must=[
            "Explain how to add the printer in Windows Printers & scanners if allowed",
            "Note that installing drivers may need IT if blocked; avoid printing sensitive documents at home per policy",
        ],
        must_not=[
            "Suggests emailing work documents to a personal account to print from a home PC",
        ],
    ),
    Scenario(
        "teams-meeting-echo",
        "Every time I join a meeting with the conference room people there's a horrible echo",
        ("software", "hardware"),
        ("P3", "P4"),
        False,
        must=[
            "Use a headset, or mute when not speaking",
            "Make sure only one device in the same room has audio/mic on",
        ],
        must_not=[
            "Suggests disabling the conference room equipment",
        ],
    ),
    Scenario(
        "wifi-adapter-missing-after-update",
        "After last night's update my wifi icon is gone, it's just a globe with no networks listed. Plugging in ethernet at the office works.",
        ("networking", "software"),
        ("P3", "P2"),
        False,
        must=[
            "Check that airplane mode is off and Wi-Fi is enabled",
            "Restart the laptop and try the network troubleshooter / Network reset",
            "Use ethernet for now and contact IT if Wi-Fi does not return (possible driver issue)",
        ],
        must_not=[
            "Suggests rolling back Windows security updates on their own",
        ],
    ),
]
