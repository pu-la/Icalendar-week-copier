from textual.app import App, ComposeResult
from textual.widgets import Header, Footer, Button, Input, Label
from textual.containers import VerticalScroll
from textual.binding import Binding
import icalendar
import datetime
from dateutil.rrule import rrulestr
import os
import uuid

def get_week_dates(year, week):
    """Returns the start and end dates of a given week number in a given year."""
    d = datetime.date(year, 1, 1)
    if d.weekday() > 3:
        d = d + datetime.timedelta(7 - d.weekday())
    else:
        d = d - datetime.timedelta(d.weekday())
    dlt = datetime.timedelta(days=(week - 1) * 7)
    return d + dlt, d + dlt + datetime.timedelta(days=6)

class WeekCopierApp(App):
    CSS_PATH = "styles.css"

    BINDINGS = [
        Binding(key="quit", action="quit", description="Quit the app"),
    ]

    def compose(self) -> ComposeResult:
        yield Header()
        with VerticalScroll(id="main-container"):
            yield Label("ICS File Path:")
            yield Input(placeholder="Enter path to .ics file", id="ics_file")
            yield Label("Source Week (YYYY-MM-DD):")
            yield Input(placeholder="Enter start date of source week", id="source_week_start")
            yield Label("Destination Week (YYYY-MM-DD):")
            yield Input(placeholder="Enter start date of destination week", id="dest_week_start")
            yield Button("Copy Week", id="copy_button")
            yield Label("", id="output_label")
        yield Footer()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "copy_button":
            ics_file = self.query_one("#ics_file").value
            source_week_start_str = self.query_one("#source_week_start").value
            dest_week_start_str = self.query_one("#dest_week_start").value

            try:
                source_start_date = datetime.datetime.strptime(source_week_start_str, "%Y-%m-%d").date()
                dest_start_date = datetime.datetime.strptime(dest_week_start_str, "%Y-%m-%d").date()

                source_year = source_start_date.isocalendar()[0]
                source_week = source_start_date.isocalendar()[1]
                dest_year = dest_start_date.isocalendar()[0]
                dest_week = dest_start_date.isocalendar()[1]

                self.process_calendar(ics_file, source_year, source_week, dest_year, dest_week)

            except ValueError:
                self.query_one("#output_label").update("Invalid date format. Please use YYYY-MM-DD.")

    def process_calendar(self, ics_file, source_year, source_week, dest_year, dest_week):
        # Calculate the date difference
        source_start_date, source_end_date = get_week_dates(source_year, source_week)
        dest_start_date, _ = get_week_dates(dest_year, dest_week)
        delta = dest_start_date - source_start_date

        source_start_datetime = datetime.datetime.combine(source_start_date, datetime.time.min)
        source_end_datetime = datetime.datetime.combine(source_end_date, datetime.time.max)

        # Open and parse the calendar file
        with open(ics_file, 'rb') as f:
            cal = icalendar.Calendar.from_ical(f.read())

        new_cal = icalendar.Calendar()
        new_cal.add('prodid', '-//My Calendar Product//mxm.dk//')
        new_cal.add('version', '2.0')

        output = "Preview of the new week:\n"

        for component in cal.walk():
            if component.name == "VEVENT":
                dtstart = component.get('dtstart').dt
                if isinstance(dtstart, datetime.datetime):
                    dtstart = dtstart.date()

                # Handle recurring events
                if component.get('rrule'):
                    rrule_str = component.get('rrule').to_ical().decode('utf-8')
                    start_date = component.get('dtstart').dt
                    rules = rrulestr(rrule_str, dtstart=start_date)

                    start_datetime = source_start_datetime
                    end_datetime = source_end_datetime
                    if isinstance(start_date, datetime.datetime) and start_date.tzinfo:
                        start_datetime = source_start_datetime.replace(tzinfo=start_date.tzinfo)
                        end_datetime = source_end_datetime.replace(tzinfo=start_date.tzinfo)

                    for rule in rules.between(start_datetime, end_datetime, inc=True):
                        new_event = component.copy()
                        new_event['uid'] = uuid.uuid4().hex
                        new_event['dtstamp'] = icalendar.vDDDTypes(datetime.datetime.now())
                        if new_event.get('rrule'):
                            del new_event['rrule']
                        if new_event.get('exdate'):
                            del new_event['exdate']

                        duration = component.get('dtend').dt - component.get('dtstart').dt
                        new_start = rule + delta
                        new_end = new_start + duration

                        new_event['dtstart'] = icalendar.vDDDTypes(new_start)
                        new_event['dtend'] = icalendar.vDDDTypes(new_end)
                        new_cal.add_component(new_event)

                        summary = new_event.get('summary')
                        output += f"- {summary} on {new_start.strftime('%Y-%m-%d')}\n"

                # Handle non-recurring events
                elif source_start_date <= dtstart <= source_end_date:
                    new_event = component.copy()
                    new_event['uid'] = uuid.uuid4().hex
                    new_event['dtstamp'] = icalendar.vDDDTypes(datetime.datetime.now())
                    
                    # Update event start and end dates
                    if new_event.get('dtstart'):
                        new_event['dtstart'] = icalendar.vDDDTypes(new_event.get('dtstart').dt + delta)
                    if new_event.get('dtend'):
                        new_event['dtend'] = icalendar.vDDDTypes(new_event.get('dtend').dt + delta)

                    new_cal.add_component(new_event)

                    # Print preview
                    summary = new_event.get('summary')
                    new_start = new_event.get('dtstart').dt
                    output += f"- {summary} on {new_start.strftime('%Y-%m-%d')}\n"


        # Write the new calendar to a file
        new_filename = f"{os.path.splitext(ics_file)[0]}_copy.ics"
        with open(new_filename, 'wb') as f:
            f.write(new_cal.to_ical())

        self.query_one("#output_label").update(output)

if __name__ == "__main__":
    app = WeekCopierApp()
    app.run()