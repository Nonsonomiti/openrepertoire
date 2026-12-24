# OpenRepertoire: user guide

OpenRepertoire helps you memorise chess openings. You load a course or a study, the app teaches you each line move by move, then brings it back at the right moment so you don't forget it. It runs on your own computer, your data stays with you, and it is free.

Italian version: [GUIDA.md](GUIDA.md)

## Contents

1. [Install and start](#1-install-and-start)
2. [The basics](#2-the-basics)
3. [Importing courses and studies](#3-importing-courses-and-studies)
4. [Learning and reviewing](#4-learning-and-reviewing)
5. [Managing your repertoire](#5-managing-your-repertoire)
6. [Explore](#6-explore)
7. [Stats](#7-stats)
8. [The Personal area](#8-the-personal-area)
9. [Using it from your phone](#9-using-it-from-your-phone)
10. [Lichess token](#10-lichess-token)
11. [Backup and moving to another computer](#11-backup-and-moving-to-another-computer)
12. [Keyboard shortcuts](#12-keyboard-shortcuts)
13. [Troubleshooting](#13-troubleshooting)

## 1. Install and start

Download the file for your system from the [releases page](https://github.com/Nonsonomiti/openrepertoire/releases). You don't need to install anything else.

**Windows.** Download `OpenRepertoire-Windows.zip`, extract `OpenRepertoire.exe` and open it. The first time, Windows may say "Windows protected your PC" because the app isn't signed: click More info, then Run anyway.

**Mac.** Download `OpenRepertoire-macOS-AppleSilicon.zip` (M1, M2, M3, M4 chips) or `OpenRepertoire-macOS-Intel.zip`. Extract `OpenRepertoire.app` and move it to Applications. The first time, macOS blocks it because it isn't signed by Apple: go to System Settings → Privacy & Security and click Open Anyway.

**Linux.** Download `OpenRepertoire-Linux.tar.gz`, extract `OpenRepertoire` and open it with a double click or with `./OpenRepertoire` from a terminal.

The app opens in your browser and keeps running in the background. On a Mac it has no Dock icon. Opening it again just reopens the page. To quit: the "⋯" menu at the top → Quit the app.

**Automatic updates.** Every time you open the app, it asks GitHub whether a new version is out. If there is one, it downloads it, checks it, replaces itself and restarts: the browser shows "Updating", then the app. You don't have to press anything.

- Your data doesn't change, and before each update the app keeps a copy of it in `backups/prima-della-X.Y.Z` (the last 3 are kept).
- The new version is first tried on a copy of your data. If it doesn't start, the previous one comes back by itself.
- Without internet the app opens as usual. If the download is slow, you get into the app after a minute anyway: it finishes in the background and is installed the next time you open it.
- The app never restarts while you study, only when you open it.
- On a Mac, move it to Applications before opening it: it can't update itself from Downloads. If it can't update, it tells you.
- Your version is shown at the bottom of the "⋯" menu. If you run the source code, you update from GitHub, not here.

Automatic updates start with the version after 1.2.2: if you have 1.2.2 or earlier, download it by hand one last time.

**Language.** The IT/EN button at the top switches between Italian and English. The app remembers your choice. On first start it follows your browser's language.

**From source (optional).** If you prefer the code, download it and run `MacOS_start_app.command`, `Windows_start_app.bat` or `start.sh`. You need Python 3; the other dependencies install themselves.

## 2. The basics

At the top left there are two areas:

- **Courses**: the PGN files you loaded. Sections: Learn, Repertoire, Explore, Review, Stats.
- **Personal**: tools that don't start from a course. Sections: Games, Opponent, Build, Sparring, Endgames.

A few words used throughout:

- **Line**: one sequence of moves to memorise.
- **Course** and **chapter**: how lines are grouped.
- The number at the top right is how many lines are due today.
- The theme icon at the top right offers five colour themes and, below them, the settings: board colours, pieces, board size, animation speed, sounds and the review options.

No files yet? On the empty Repertoire page, press "Load an example course" to try the app in a minute.

## 3. Importing courses and studies

Go to Repertoire → **Import course (PGN)**.

1. Choose your colour: White, Black or Automatic.
2. Choose the PGN file.
3. Press Load file.

The course takes the file's name. If you import the same lines twice, the duplicates are skipped, so your progress is safe. Lines with illegal moves are skipped and the app tells you how many. The file can be at most 8 MB.

**Updating a course.** When the author publishes a new version of a course you already have, pick that course in the menu above the file ("Update: …") instead of "New course". Before changing anything the app shows you the differences: new lines, removed lines and unchanged lines. Unchanged lines keep their reviews and stats (and your chapter); if the author changed the comments, they get the new ones. Lines that are no longer in the new version go to the bin, where you can restore them.

A line identical to one you already have in another course (same starting position and same moves) isn't copied: it stays in its course, with its progress, and you review it only once. The app tells you how many there are and which courses they're in, so you know they're missing from the new course. In the editor too, saving a line that already exists in another course tells you which one.

**Automatic** takes the colour from the Lichess study board. If there isn't one and the PGN starts from a set position, you play the side to move. This suits tactics and strategy courses.

**Lichess studies.** Download the study's PGN from Lichess and import it. The app reads the study name as the course, the chapter name as the chapter, and the board orientation as your colour (choose Automatic).

**From a Lichess study, without a file.** At the bottom of the panel, pick one of your studies from the list or paste a study link, then press Import study. An empty course = the study name; Automatic takes the colour from each chapter's board; "Each branch is a line to study" is already ticked. If you import it again after changing it on Lichess, only the new lines arrive and your progress stays. Public studies can be imported from their link without a token; listing your private studies needs a [token with study permissions](#10-lichess-token).

**"Each branch is a line to study".** Tick this for Lichess studies and for repertoires you built yourself with ChessBase or SCID: every branch becomes its own line. Leave it off for courses you bought: there the branches are the author's ideas, so only the main line is studied and the side moves appear under the move's comment, with the author's text in the same order as the PGN: each branch in brackets, branches inside branches in their place. Click a move to see it on the board from its own position. In PGNs converted from Chessable courses (chessable-to-pgn) every move mentioned in the text is a branch, so there the text reads straight through, without brackets, as in the course. Text written before the first move (introductions, model games) appears with the first move. A course imported with an earlier version gets its branch text back if you import it again, picking it in "Update: …".

Arrows and circles drawn by the author in the PGN appear on the board by themselves.

## 4. Learning and reviewing

**Learn** picks the first line you haven't studied. A new line goes through these stages:

1. **Stage 1**: the app shows the move to play with the author's comment, plus an arrow. Play it on the board, or press "Let me move" (Space) first.
2. **Stage 2**: you replay the whole line from memory, twice.
3. **Mistake review**: if you went wrong, you repeat those exact positions for three rounds.

The line then leaves the "to learn" list and comes back in **Review** when it's due.

**How the schedule works.** You don't rate yourself: the app counts your mistakes in proportion to your moves in the line (without the skipped opening). No mistakes means Easy. One mistake means Remembered if the line has at least 10 of your moves, otherwise Hard. Two or more mistakes mean Hard up to one mistake every four moves, Forgotten beyond that. A line played correctly returns after 6 hours, 1 day, 3 days, 7 days, then at growing intervals up to 6 months at most. A forgotten line doesn't start from scratch: its interval drops to about a third (1 day at least), so a line at 6 months comes back after 54 days. You repeat your mistakes straight away, at the end of the line. Each line also has an ease, which sets how fast its intervals grow: it drops a little with mistakes and recovers with correct reviews.

**Due today.** A line is due for the whole day it falls due on, and the day ends at 4 in the morning: in the morning you already see the lines due tonight, and the counter at the top counts them all. The exception is the first review after learning a line, which comes after exactly 6 hours.

**During training:**

- **Hint** (H): first shows the piece, then the move. It counts as a mistake.
- **Blindfold** (B): hides the pieces. A field appears below the board where you type the move and press Enter: `Nf3`, `exd5`, `O-O` (`0-0` works too), `e8=Q`, or coordinates such as `g1f3`. A typed move counts like a dragged one; a move that can't be played from the position doesn't count as a mistake. With the field empty, Space moves on as usual, and Esc leaves the field. It also works in the position drills (weak spots and branch points).
- **Flip** (F): turns the board round.
- **Analyse on Lichess**: opens the position on the Lichess site.
- **Pause**: takes the line out of review and moves on to the next one.

**Reading a line.** Click a line in Repertoire to walk through it with its comments, without being tested. Use Space or the arrow keys. Moves in comments can be clicked to see them on the board; when a comment gives a starting position (courses exported from Chessable write it as a FEN), the moves after it start from there. A FEN written out in the text becomes the label "position, White/Black to move": click it to see the position, then click the moves that follow.

**The list on the left.** In Learn, Review and reading, the list follows your groups, and the next line comes in the order you see: you study one group at a time. In Review the lines most overdue for their interval come first: courses and chapters are in order of urgency, and so are the lines inside each chapter. If you don't finish the list, the ones left are those that can wait.

**New lines per day.** In the theme menu at the top you choose how many new lines to learn a day (20 by default, 0 = no limit). Once you reach it, Learn stops and tells you, so you don't get an avalanche of reviews in the following days. **Continue anyway** lifts the limit until tomorrow.

**Reviewing ahead of time.** Before a tournament, the clock icon on a course or chapter makes its lines reviewable now. The schedule isn't otherwise changed.

**Prepare a tournament.** The calendar icon on a course or group asks for the tournament day and spreads its learned lines over the days left, the same number each day: you review each one at least once before, and the tournament day stays free. The most urgent come first; lines already due before their day stay as they are. Only the due date changes: after the review the schedule carries on as usual. Lines not learned yet and paused lines are left out. The message tells you how many lines a day to expect, and **Cancel** puts the old due dates back.

**Random review.** The crossed arrows on a group, course or chapter start a review of its lines due today, in random order. In Review, **Random review** does the same for the whole repertoire (or the active group). Ratings count as in a normal review, and a reviewed line leaves the list on the left straight away.

**Pausing.** A paused line is out of review: no due dates, badge or random review until you resume it. Its schedule and statistics stay. Pause it with the **Pause** button while reviewing it, or with the pause icon on its row in Repertoire, which also resumes it.

**Moves from another line.** If in review you play a move your repertoire has from that position but in another line (or in an author's branch), it isn't a mistake: the app tells you and asks you to try again.

**Branch point drill.** In Review, **Branch points** quizzes you only on the positions where the opponent has two or more replies in your repertoire: for each one a reply arrives and you play your move. These are the spots where people really go wrong; moves that are the same in every line are skipped. It uses the learned, unpaused lines of the active group; in Explore, **Drill branch points** does the same with the chosen course and colour. Each round takes up to 20: first the ones you miss most, the rest in random order. It works like the weak spot drill (see [Stats](#7-stats)) and the lines' schedule doesn't change.

**Tree review.** In Review, **Tree** has you play a game inside your repertoire from the first move: the opponent picks one of the replies you prepared, you play yours, until the line ends. Replies come up in proportion to how often they're played in the Lichess database (same speeds and ratings as the Database panel in Explore) if you linked your token, otherwise in proportion to how many of your lines contain them. It uses the learned, unpaused lines of the active group, one colour per game in turn; in Explore, **Tree review** does the same with the chosen course and colour. If you go wrong you try again, and the position goes into the weak spot map; the lines' schedule doesn't change. At the end, Space (or **Another game**) starts a new one.

**Skipping what you know.** In the theme menu at the top, under Review, you can turn on "Skip the opening you already played correctly today". Lines sharing their first moves then start where they differ.

## 5. Managing your repertoire

The Repertoire page lists all lines by course and chapter. A filter box searches titles, courses and chapters. The coloured dot beside each line shows its status: to learn, to review, scheduled or paused (two bars).

Icons on each row let you:

- **Course**: learn it, review it in random order, make it reviewable now, prepare it for a tournament, choose its groups, rename it, delete it. Deleting a whole course asks you to type `delete` to confirm.
- **Chapter**: add a line, review it in random order, make it reviewable now, add it to one or more groups, rename it, merge it into another chapter.
- **Line**: edit moves, duplicate into a new line, pause or resume it, export, move to another course or chapter, delete.

**Bin.** A deleted course or line goes to the bin for 30 days, with its progress, stats and groups. Right after deleting, **Restore** appears for a few seconds; later you'll find them in the "⋯" menu → **Bin**, where you can restore them or delete them forever. If you've re-imported the same lines in the meantime, restoring keeps the ones you have and doesn't overwrite them.

### Course groups

**New group** (next to the filter) creates a collection to study on its own, for example the repertoire you play right now. A slash also creates a subgroup: `Active/Sicilian`. A group moves nothing: it collects whole courses and single chapters, from different courses too, and every chapter still stays in its course. The folder icon on a course or a chapter opens the group checkboxes: put it in several groups at once or take it out, and type a new group's name. For a chapter, the groups holding the whole course are ticked too: untick one and only that chapter leaves, the others stay. Inside a group, the **Chapters in this group** button (the tick on the course) lists all of the course's chapters: choose which belong there, for example 80 chapters of a study in the Sicilian group and the other 20 in the French one, while the whole course stays in Archive. The course shows "80 of 100 chapters" when only part of it is in the group. In Repertoire the course appears with its content in every group holding it, and outside the groups if the whole course is in none. Each group can be learned, reviewed in random order, made reviewable now, prepared for a tournament, given a subgroup, renamed or ungrouped (its courses, chapters and subgroups move up one level; no lines are deleted).

Once at least one group exists, an **active group** menu appears at the top next to the review counter. Pick a group and Learn, Review, Repertoire, Explore, Stats, search and export work only on its courses, subgroups included; the counter counts only its reviews. "All courses" removes the filter. The choice is saved on that device; the study streak always counts everything.

**Create / edit → New line** opens the editor. Play the moves on the board, then give a title, course, chapter and colour. Typing a new course or chapter name creates it. "Set up position" lets you start from any position by dragging pieces and setting the side to move, castling and en passant.

**Find position** tells you which lines reach a position: paste a FEN or use the one on the board. The side to move counts (with only the piece placement both sides match), castling and en passant don't.

**Export / backup** downloads your lines as PGN: everything, one course, one chapter, or lines you tick by hand. Options:

- **Moves only**: no comments, for a clean file.
- **Merge the lines into a tree**: gives one branching chapter on Lichess instead of many nearly identical ones.
- **Merge the chapters too**: one chapter per course, and you can pick which chapters to include.

Without "moves only", importing the file again restores course, chapter and colour.

**Into a Lichess study.** With the same selection (course, chapters, ticked lines, "Moves only", "Merge the chapters too") press **Create Lichess study**: the app creates a new study on your account, private, unlisted or public, with one branching chapter for each course chapter and the board from your colour. When it's done the link appears. Lichess allows at most 64 chapters per study and 3000 moves per chapter: beyond that the app splits into several studies ("Course (1/2)") or chapters ("Chapter (2)"). Lichess allows 30 new studies a day. You need a [token allowed to write studies](#10-lichess-token).

## 6. Explore

Explore shows your whole repertoire as a tree. Choose the colour and course at the top, then play moves on the board or click them in the lists. The left and right arrows go back and forward.

- **Continuations in the repertoire**: your moves from this position and how many lines use them.
- **Coverage gap**: a warning when it's your turn and no move is prepared.
- **Lines ending here**: click to open them.
- **Lines from a custom position**: endgames and tactics that start from a FEN can't be reached from the initial position. From the initial position you find them in this list: click one to explore those lines from there; "Back to the initial position" takes you back to the opening tree.
- **Note**: write your own notes on a position and tag them Key position, Needs analysis or Idea. A note belongs to the position, so it also appears if you reach it by another move order. The same note shows up, and can be edited, while you read a line. The **Position notes** list lives in Repertoire: each note has a thumbnail of the position, a filter by tag, "Open in Explore" and a link to Lichess. Your notes never change the course's comments.
- **Lichess database**: moves really played, from masters or online games, with filters by year, time control and rating. A tick marks moves in your repertoire; a warning sign marks opponent moves you have no reply to. It shows the share of games your repertoire covers, and model games with masters. This needs the [token](#10-lichess-token).
- **Repertoire coverage**: **Find the gaps** follows your repertoire (colour and course chosen at the top) with the opponent's replies in the proportions of the Lichess database, using the Database panel's choices (masters or online, years, time controls, rating). It tells you how many games reach the end of one of your lines and lists the replies played at least 2% of the time that you have no prepared move for, the ones you'll meet most often first (the percentage is of your games, not of that single position). Click a gap to open the position with the database: → plays the reply. It queries at most 30 positions, starting with the ones you reach most often; the rest is reported as "not explored". You need the [token](#10-lichess-token). To build the answer straight away there's **Build** in the Personal area.
- **Lichess analysis (cloud)**: engine evaluation and best lines, when Lichess has them for that position. No token needed.
- **Transpositions & conflicts**: positions reached by more than one move order. "Conflict" means you have two different moves of yours from the same position. Below the conflict are your moves with how many lines play each: click the one to keep and the lines playing the others from that position are paused. Nothing is deleted: **Cancel** in the message resumes them straight away, or you resume them one by one from the Repertoire. When only one active move is left the conflict shows as "resolved".

## 7. Stats

Totals, accuracy, your study streak, recall rate over the last 14 days, accuracy by course and colour, the study calendar, reviews coming up in the next 30 days, and your hardest lines. The hardest are the ones you get wrong most often in your last 10 reviews, not the ones with the most mistakes overall: a line you used to miss months ago and now know doesn't show up. Click one to read it again.

**Study calendar.** One square for each day of the last six months, one column per week: the darker it is, the more reviews you did that day (courses and endgames, like the streak). Hover a square for the exact number. Lines keep their last 20 reviews, so the older months may show fewer than you did. Below, **Upcoming reviews** shows the next 30 days with the daily average and the busiest day: if you see an avalanche coming, slow down on new lines (theme menu) or spread the work with **Prepare a tournament**.

**Positions where you go wrong most.** Below the hardest lines are the positions where you make the most mistakes, each with a small board. Mistakes are counted move by move and added up per position: if several lines go through the same position (even by another move order), your mistakes there count for all of them. The last 8 attempts at each of your moves in reviews count, so a move you now know drops out quickly. Click the small board to open the line at that position. **Drill these** quizzes you on those positions only: the opponent's move arrives and you play yours. Any move your repertoire plays from there is accepted. If you go wrong you see the arrow, play the right move and the position goes back to the end of the queue, once. The result of the first try goes into the map; the lines' schedule doesn't change.

## 8. The Personal area

Games, opponents and endgames are stored separately from your courses (`games.json` and `personal.json`). Build and Sparring need the [token](#10-lichess-token).

**Games.** Pick the site, enter your username and press Download: games are public, so no password is needed. You can add several accounts, even on the same site (for example your main one and one for blitz). The app compares the games with your repertoire and shows:

- **Where you deviated**: you played something else where you had a prepared move. "Review" puts those lines back into review.
- **Where the opponent left the repertoire**: a move you have no reply to. "Prepare" opens the editor with the line already played up to there.
- **Your lines in your games**: for each repertoire line, how many games went through it, your score (+won =drawn −lost) and how many reached the end of your preparation. Click to put the line on the board; "Open" opens it in the explorer.

Next to every deviation and exit you see the share of points you score in those games (win 1, draw ½). "Sort → Where you lose most points" puts the positions that cost you most at the top, instead of the most frequent.

**Filters.** Time control (bullet, blitz, rapid, classical, correspondence; none ticked = all), period (last 3, 6, 12 months, 2 years or all time) and "Rated only" apply to the numbers, the lists and the board. With several accounts, the Account boxes choose which ones count (none ticked = all). Filters stay as you left them. Games downloaded before the app recorded whether they were rated don't count with "Rated only": "complete them" downloads them again and fixes them.

The board lets you browse what you played from each position, with results.

**From your games to your repertoire.** What you actually play becomes repertoire with one click, always and only when you decide:

- In the tree, on your turn, your moves outside the repertoire have a **+**: it adds the line (from the starting position up to that move) to the course named in "With + the line goes into the course", the same one as Build ("My repertoire" by default). If it extends a line of that course it replaces it instead of leaving a duplicate; if it's already there, you're told.
- **Where the opponent left the repertoire** shows how you replied, with your score; "Add" saves the reply you play most often, "Prepare" opens the editor as before.
- **Your deviations that work**: moves outside the repertoire played at least 3 times where you score at least 50% and 10 percentage points more than the prepared move from the same position (60% if you never played the prepared move). It's only a suggestion: "Add" puts it in the repertoire.
- **The first mistake after theory** (Lichess only): in games analysed by the computer on Lichess, your first mistake or blunder in the first 8 moves after the end of your preparation, with the best move and the evaluation before and after. "Add" puts the best move in the repertoire. Only games you had analysed on Lichess count (Chess.com doesn't provide the analysis). If you have them analysed after downloading them, "complete the analyses" fetches them.
- **Engine evaluation**: on your turn, the tree's moves show Stockfish's evaluation from the Lichess cloud (the top 5 moves, when the position is in the cloud). Turn it off with the box under the tree.

Added lines carry no comments: just the moves.

The first download fetches your latest games (100, 300, 1000 or 3000). After that, Download only fetches new games. "older", next to the account, adds games from before the oldest one you have; once you have them all it shows "all". Downloads run in the background: you see how many games have arrived and can cancel, and the games already downloaded are kept. "update" fetches the new games of one account, "Update all" those of every account. With "Update automatically when you open this section" (on by default) new games arrive by themselves, at most once every 15 minutes.

**Opponent.** Enter the username of someone you're about to play and your colour. The app downloads their public games ("download again" only adds the new ones) and tells you what they play, where they leave your repertoire, and which of your lines matter against them. Next to each of their exits you see the share of points they score in those games. The same time control, period and "Rated only" filters apply here too. "Review these lines" starts one session with just those.

- **The same player on the other site**: if they also have an account on the other site (for example Lichess and Chess.com), enter it here. The games of both accounts go into one report and one tree; the two accounts stay linked, so the opponent's button reopens both and "forget" removes both.
- **Source: Whole history on Lichess**: instead of downloading their games, the app uses the Lichess player explorer, which knows all their games. The report follows your repertoire through their games, starting from the positions they reach most often (40 positions at most, one request each); the tree shows their moves from any position. The first time, Lichess has to read their games: for someone with many games this can take a few minutes, and the app shows how many it has read so far. It only works with a Lichess account and needs the [token](#10-lichess-token). The time control, period and "Rated only" filters apply here too.

**Build.** Create a repertoire without a course. On your turn you choose a move; on the opponent's turn the app shows their most played replies in the database and marks those still to cover. You set the threshold (for example, replies played in at least 5% of games). "Save this line" stores it and takes you back to the opponent's last branching point. Lines go into a course of yours, "My repertoire" by default, and you study them from Courses.

**Sparring.** Play against the database: the opponent picks moves like real players at the chosen level, in proportion to how often they're played. Your moves are checked against your repertoire. At the end you see the replies you're missing, and you can prepare them or save the game as a line. The game ends when the database runs out of games.

**Endgames.** Lucena, Philidor, king and pawn, basic mates and more. You play against the Lichess tablebase, which defends perfectly, and positions come back with the same spaced repetition as your lines. Add your own under "Add a position": a FEN with 7 pieces at most. You play the side to move, and the tablebase decides whether the goal is to win or to hold the draw.

## 9. Using it from your phone

1. On the computer, click the phone icon at the top → Turn on.
2. Scan the QR code with your phone's camera. Phone and computer must be on the same Wi-Fi.
3. Enter the PIN shown on the computer. It's asked only once.

On the phone, Share → Add to Home Screen opens it full screen like an app. Your data stays on the computer, which must be on with the app open. The first time, the computer may ask whether to allow incoming connections: answer Allow. "New PIN" logs out the phones already connected.

Away from home it works with a private network such as Tailscale (free), installed on both computer and phone.

## 10. Lichess token

The Lichess database (Explore, Build, Sparring) needs a free personal token.

1. Sign in to Lichess and open [the token page](https://lichess.org/account/oauth/token/create?description=openrepertoire). You don't need to tick any permission.
2. Create the token and copy it.
3. In the app go to Courses → Explore → open "Lichess database", paste it and press Save.

The token stays on your computer in `lichess_token.txt`.

**Studies.** To import your private studies and to create studies from the app, the token needs the "Read private studies" (`study:read`) and "Create, update, delete studies" (`study:write`) permissions. Use [this link](https://lichess.org/account/oauth/token/create?scopes[]=study:read&scopes[]=study:write&description=openrepertoire), which ticks them for you, and paste the new token in Repertoire → Import course → From a Lichess study (or in Explore: it's the same token and also works for the database). Public studies can be imported from their link without one.

## 11. Backup and moving to another computer

"⋯" menu → **Data folder** shows where everything is and opens it. To back up or move your data, copy these files:

- `repertoire.json`: courses (lines, moves and comments)
- `progress.json`: review progress (schedule, stats, pauses)
- `personal.json`: endgames, notes, groups
- `games.json`: downloaded games and opponents
- `lichess_token.txt`: your token

The default locations are `Library/Application Support/OpenRepertoire` in your home folder on a Mac, `%APPDATA%\OpenRepertoire` on Windows and `~/.local/share/openrepertoire` on Linux. With the source-code version, the files sit next to `app.py`.

**Automatic copies.** On the first save of each day the app copies `repertoire.json`, `progress.json` and `personal.json` into the `backups` subfolder (for example `backups/repertoire-20261211.json`) and keeps the last 14 copies of each. To go back to an earlier day, quit the app and copy that file over `repertoire.json` (or `personal.json`), removing the date from the name; for courses, copy the `repertoire-` and `progress-` files of the same day together. `trash.json` holds the bin.

Up to version 1.1.5 your progress lived inside `repertoire.json`: on first launch the app moves it into `progress.json` by itself, so a review saves only that and is instant even with thousands of lines. Before that it keeps a full copy of the file as it was, `backups/repertoire-prima-della-divisione-….json`, which is never deleted.

You can also keep a PGN copy with Export / backup, though that doesn't include your progress.

## 12. Keyboard shortcuts

| Key | Action |
| --- | --- |
| Space | Next / confirm |
| ← → | Previous / next move (reading, Explore, Games, Opponent, Build) |
| F | Flip the board |
| H | Hint (review and endgames) |
| B | Blindfold |
| ? | Show the shortcuts |
| Esc | Close menus and windows |
| Right-click on the board | Draw arrows and circles (one click clears them) |

## 13. Troubleshooting

- **The app doesn't update**: quit it from the "⋯" menu and open it again. If the version at the bottom of the menu is still old, download the latest from the [releases page](https://github.com/Nonsonomiti/openrepertoire/releases): your data stays. The reason is written in `openrepertoire.log`, in the data folder.
- **What works offline?** Learning, reviewing and managing your repertoire. The Lichess database, cloud analysis, tablebase and game downloads need internet.
- **"Lichess isn't responding" with a certificate error** (source-code version only): Python is missing its certificates. On a Mac open Applications → Python 3.x → Install Certificates.command and restart the app, or run `python3 -m pip install --user certifi`.
- **Too many requests**: Lichess limits how fast you can ask. Wait a minute.
- **The phone can't connect**: check both are on the same Wi-Fi and the app is open on the computer, then reopen the phone window on the computer.

Bug reports and suggestions: @nonsonomiti on Instagram.
