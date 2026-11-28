<p align="center"><img src="media/logo-256.png" alt="DingCalc logo" width="160"></p>

# DingCalc

A **WoW Forever** addon that tells you how many **kills** and **quests** you need to reach the next level, live, in game. It shows the same tables as Wowhead's *WoW Forever experience calculator*, worked out for your current level and XP.

## Features

- **Window** (`/ding`): your XP to next level, with an XP bar and rested XP. It shows:
  - a **Normal / Elite / Dungeon** button (top right) that switches both tables at once;
  - a **kills table** with one row per difficulty color, shown as a dot: **green**, **yellow** and **orange** (red mobs are left out). Each row shows the median (P50) XP per kill over the mob levels in that color, and the kills needed at that XP. Elite mobs give 2x XP. Dungeon mobs give 60% of their Classic Era XP (WoW Forever hotfix of November 8), so 1.2x, or 40% less than a world elite;
  - a **quests table**, by the same colors: the median XP per quest over the quest levels in that color (with the penalty once you are 6+ levels above the quest), and how many quests you need;
  - your **quest log**: total XP of the quests in your log, and the share of what you need;
  - your **target**: kills to ding on the mob you are targeting.
- **XP bar**: a full-width strip docked at the bottom of the screen (like Titan Panel) with your level, XP, live **XP per hour** for this **session**, the **last hour**, **this level** and this **character**, and the **time to ding** at your current pace. Hover it for the XP and time played behind each rate; left-click opens the window, right-click moves it to the top or bottom of the screen.
- **Tooltip**: a "Kills to ding: N" line when you hover an enemy mob (with the dungeon XP penalty when you are inside a dungeon).
- **Rested XP** is counted: kills give double XP until the pool runs out.
- **Well-Rested (+3%)** and **Well Fed (+5% kills)** checkboxes, saved per character.
- **Built-in quest XP for every level**: typical quest XP per quest level and type, computed from the Forever quest data of [QuestieDB](https://github.com/Questie/QuestieDB). It is refreshed with each DingCalc release, so it doesn't depend on what you have played.
- **Learns from your journey**: every quest you turn in is recorded, and fills in the levels the built-in data lacks. The data is shared by all characters on your account.
- Mob levels are colored by difficulty (red, orange, yellow, green, gray).

## Install

1. Download this repo (**Code → Download ZIP**, or `git clone`) and put it in the **Interface/AddOns** folder of your **WoW Forever** install.
2. The folder must be named exactly `DingCalc`. A ZIP download unpacks as `DingCalc-main`, so rename it.
3. Restart the game, or `/reload`, and check that DingCalc is enabled in the AddOns list.

## Commands

| Command | Effect |
| --- | --- |
| `/ding` or `/dingcalc` | Show or hide the window |
| `/ding tooltip` | Turn the tooltip line on or off |
| `/ding reset` | Move the window back to the center of the screen |
| `/ding quests` | List the quests in your log and the type (normal / elite / dungeon) DingCalc detects for each |
| `/ding stats` | For the quest type shown in the window: where the built-in data comes from, then each quest level you have turned in quests for: turn-ins, median, average and range |
| `/ding bar` | Show or hide the XP bar |
| `/ding bar top` / `/ding bar bottom` | Dock the XP bar at the top or bottom of the screen (right-click on the bar does the same) |
| `/ding rate` | XP per hour of this character level by level, then of every character on the account |
| `/ding resetrate` | Forget this character's XP rate data |
| `/ding resetquests` | Forget the learned quest XP (for all characters) |

You can drag the window to move it.

What is saved where:

- **Per account** (`DingCalcDB`): learned quest XP, window position, tooltip on/off, XP bar on/off and position. Quest XP depends only on the quest, so every character adds to and uses the same table.
- **Per character** (`DingCalcCharDB`): the Well-Rested and Well Fed checkboxes, and the XP rate data (session, last hour, per level, total).
- The account file also keeps a one-line summary per character (level, XP/h, time played) for `/ding rate`.

## How XP per hour is measured

- Every XP gain counts (kills, quests, exploration), including across a level-up.
- Only **play time** counts: logged in, not AFK, below level 60. So it is XP per hour of play, not per hour of the clock.
- **Session**: since you logged in. A logout shorter than 5 minutes (a `/reload`) keeps the session.
- **Last hour**: the last 60 minutes of the clock. Time logged out or AFK in that hour doesn't count against you.
- **This level** and **Character**: everything since the addon started tracking on this character.
- A rate shows once it has a minute of data. The ding ETA uses the last-hour pace, or the next one that has data.

## How XP is computed

It uses the Classic XP rules, the same as Wowhead's Forever calculator:

- **Mob XP**: `level × 5 + 45` for a same-level mob, +5% per level above you (capped at +4), reduced for lower mobs, and 0 for gray mobs. Elites give double XP.
- **Quest XP**: 80% / 60% / 50% of full XP once you are 6 / 7 / 8+ levels above the quest. On Forever the penalty stops at 50% (Classic Era goes down to 10%).
- **Quest XP per level**: built into the addon (`QuestXPData.lua`), from QuestieDB's Forever data: the level and full XP of each quest, mostly recorded from real turn-ins by Questie users on Forever. For each quest type and level, the value is the **median** (P50) full XP of those quests. Repeatable and event quests are left out, and so are small quest-chain steps (talk to X, deliver a letter: 25% of the level's full XP or less), which would drag the value far below what a quest gives. Levels with no built-in data use your own turn-ins, or are scaled from the nearest level with data (`~`).
- **Quest types** in the built-in data: **Dungeon** if the quest's zone is a dungeon or raid; otherwise **Elite** if it gives more than a normal full quest of its level (the 125% and 150% tiers of Blizzard's QuestXP table, which elite group quests use); otherwise **Normal**.
- **Quest types** of your own quests: from the quest tag (Elite, Dungeon; Raid counts as Dungeon). If the client gives no tag but the quest has a suggested group size, it counts as Elite.
- **Learning**: each turn-in is converted back to full XP (undoing the level penalty and Well-Rested) before it is kept, so turn-ins at any level count the same. Turn-ins made 8+ levels above the quest (50% XP) are ignored, because rounding makes them inaccurate.

## Updating the quest data

`tools/make_quest_xp.py` downloads QuestieDB's Forever data and rewrites `QuestXPData.lua`. It needs Python 3 and git, nothing else:

```sh
python3 tools/make_quest_xp.py            # latest QuestieDB
python3 tools/make_quest_xp.py --ref SHA  # a given QuestieDB commit
```

Run it before a release and commit the new `QuestXPData.lua`; the file records which QuestieDB commit it was built from. Only the statistics (median, mean and number of quests per level and type) are written, not QuestieDB's data itself.

## Releases

Releases follow CurseForge's three release types, read from the version / tag name (the same rule the BigWigs packager uses):

| Version in `DingCalc.toc` | Tag | CurseForge type |
| --- | --- | --- |
| `1.1.0-alpha.1` | `v1.1.0-alpha.1` | Alpha |
| `1.0.0-beta.1` | `v1.0.0-beta.1` | Beta |
| `1.0.0` | `v1.0.0` | Release |

**To cut a release, bump `## Version:` in `DingCalc.toc` and merge to `main`.** No manual tag is needed: `.github/workflows/release.yml` runs on every push to `main`, and when the version has no tag yet it:

1. runs the Lua syntax check;
2. checks the version format and builds `DingCalc-<version>.zip` (a `DingCalc/` folder with the `.toc`, the Lua file, README and LICENSE) with `.github/scripts/package.sh`, which you can also run locally;
3. creates the tag `v<version>` on that commit;
4. creates a GitHub release with the zip and a changelog built from the commits since the previous tag. Alpha and beta releases are marked as pre-releases;
5. uploads the zip to CurseForge with the matching release type, but only once these are set under *Settings → Secrets and variables → Actions*:
   - secret `CF_API_KEY`: a CurseForge API token (legacy.curseforge.com → Account → API tokens);
   - variable `CF_PROJECT_ID`: the project's numeric id;
   - variable `CF_GAME_VERSION_IDS`: comma-separated CurseForge game version ids for the Forever client.

   Without `CF_PROJECT_ID`, that step is skipped and only the GitHub release is made.

Pushes that don't change the version release nothing. Pushing a `v*` tag by hand also works.

## Logo

`media/logo.svg` is the source of the logo, with PNG exports at 512, 256 and 64 px; use `logo-512.png` as the CurseForge project logo. It is original artwork. The lettering is [Cinzel](https://github.com/NDISCOVER/Cinzel) (SIL Open Font License), converted to outlines. `media/make_logo.py` regenerates the SVG. The `media/` folder is not included in the release zip.

In the game's AddOns list, the `.toc` uses a game icon (`## IconTexture: Interface\Icons\INV_Misc_PocketWatch_01`), so no Blizzard file is copied into the addon. Clients without `IconTexture` support ignore the line.

## License

[MIT](LICENSE)

The built-in quest XP statistics are computed from [QuestieDB](https://github.com/Questie/QuestieDB)'s Forever data, by the Questie team. Thanks to them and to every Questie user whose turn-ins feed it.
