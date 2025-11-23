# Icalendar week copier
This is a small project that I use in order to copy a week to another week. I recently encountered an annoying issue at university, where I couldn't repeat weeks without them also repeating during my holidays, so I made this little script that allows me to copy a week from my google calendar to another week.

## Features
- [x] TUI
- [x] Copying of Repeated weeks
- [ ] File Autocomplete
- [ ] Readline line input
- [ ] Calendar editor

## Installation

- Using venv
Create a venv
`python3 -m venv cal`
Activate the venv
`source cal/bin/activate`
Install Required packages
`pip3 install -r requirements.txt`

## Usage
The usage boils down to the same for both the programs.
Activate the venv
`source cal/bin/activate`
Launch the program
`python3 ics_week_copier.py` or `python3 ics_week_copier_tui.py`
Enter the path to the ics file, select the source week, and then select the destination week.