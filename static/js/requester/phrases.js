// Common help-desk sentences used for inline ghost-text autocomplete.
// Matching is by prefix, so suggestions only appear once the intent is clear.

export const STARTERS = [
  "My internet isn't working",
  "An app keeps crashing",
  "I have a security concern",
];

export const PHRASES = [
  "My computer is connected to Wi-Fi, but websites won't load",
  "My internet isn't working",
  "My internet is really slow today",
  "I can't connect to the VPN",
  "I can't connect to the Wi-Fi",
  "I can't connect to the printer",
  "I can't log in to my account",
  "I can't open my email",
  "I can't access the shared drive",
  "My computer won't turn on",
  "My computer is running very slowly",
  "My computer keeps restarting",
  "My laptop isn't charging",
  "My laptop is overheating",
  "My monitor isn't displaying anything",
  "My keyboard isn't working",
  "My mouse isn't working",
  "My headset microphone isn't working",
  "Outlook crashes every time I open it",
  "Outlook isn't receiving new emails",
  "Teams keeps disconnecting during calls",
  "Excel keeps freezing",
  "An app keeps crashing",
  "I got an error message",
  "I received a suspicious email",
  "I clicked a link in a suspicious email",
  "I got a login alert that wasn't me",
  "I think my computer has a virus",
  "I lost my company laptop",
  "I have a security concern",
  "I need to reset my password",
  "I need software installed",
  "It's still not working",
  "It works now, thank you",
  "That fixed it",
  "That didn't work",
  "I tried that already",
  "I'm not sure how to do that",
  "Here is the output:",
  "The error message says:",
];

/** The best completion for what has been typed so far, or "" if none. */
export function complete(typed, candidates) {
  const text = typed.trimStart();
  if (text.length < 3 || text.includes("\n")) return "";
  const lower = text.toLowerCase();
  const match = candidates.find((c) => c.length > text.length && c.toLowerCase().startsWith(lower));
  return match ? match.slice(text.length) : "";
}
