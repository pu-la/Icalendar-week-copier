#!/usr/bin/env python3
"""
ICS Week Copier
This script copies all events from one week to another in an .ics file, including recurring events.
"""

import sys
from datetime import datetime, timedelta
from typing import List, Tuple, Dict, Optional
import re


class ICSWeekCopier:
    def __init__(self, filepath: str):
        """Initialize with the path to the .ics file."""
        self.filepath = filepath
        self.content = ""
        self.events = []
        
    def load_file(self):
        """Load the .ics file content."""
        with open(self.filepath, 'r', encoding='utf-8') as f:
            self.content = f.read()
            
    def parse_events(self):
        """Parse all events from the .ics file."""
        # Split content into individual events
        event_pattern = r'BEGIN:VEVENT.*?END:VEVENT'
        self.events = re.findall(event_pattern, self.content, re.DOTALL)
    
    def parse_datetime(self, date_str: str) -> datetime:
        """Parse a date string from iCalendar format."""
        date_str = date_str.replace('Z', '')
        
        if 'T' in date_str:
            # DateTime format
            return datetime.strptime(date_str, '%Y%m%dT%H%M%S')
        else:
            # Date only format
            return datetime.strptime(date_str, '%Y%m%d')
    
    def parse_rrule(self, rrule_str: str) -> Dict[str, str]:
        """Parse an RRULE string into its components."""
        rules = {}
        for part in rrule_str.split(';'):
            if '=' in part:
                key, value = part.split('=', 1)
                rules[key] = value
        return rules
    
    def get_recurring_instances(self, event: str, week_start: datetime, week_end: datetime) -> List[datetime]:
        """Get all instances of a recurring event that fall within the specified week."""
        instances = []
        
        # Extract DTSTART
        dtstart_match = re.search(r'DTSTART[^:]*:(\d{8}T\d{6}Z?|\d{8})', event)
        if not dtstart_match:
            return instances
        
        try:
            event_start = self.parse_datetime(dtstart_match.group(1))
        except ValueError:
            return instances
        
        # Check for RRULE
        rrule_match = re.search(r'RRULE:([^\r\n]+)', event)
        if not rrule_match:
            # Not a recurring event, check if it's in the week
            if week_start <= event_start < week_end:
                instances.append(event_start)
            return instances
        
        # Parse RRULE
        rrule = self.parse_rrule(rrule_match.group(1))
        freq = rrule.get('FREQ', '')
        
        # Get UNTIL date if specified
        until_date = None
        if 'UNTIL' in rrule:
            try:
                until_date = self.parse_datetime(rrule['UNTIL'])
            except ValueError:
                pass
        
        # Get COUNT if specified
        count = None
        if 'COUNT' in rrule:
            try:
                count = int(rrule['COUNT'])
            except ValueError:
                pass
        
        # Get INTERVAL
        interval = 1
        if 'INTERVAL' in rrule:
            try:
                interval = int(rrule['INTERVAL'])
            except ValueError:
                interval = 1
        
        # Get BYDAY for weekly recurrence
        by_day = rrule.get('BYDAY', '')
        
        # Calculate instances based on frequency
        current = event_start
        instance_count = 0
        
        # Set a reasonable limit to prevent infinite loops
        max_iterations = 1000
        iterations = 0
        
        while iterations < max_iterations:
            iterations += 1
            
            # Check if we've reached UNTIL date
            if until_date and current > until_date:
                break
            
            # Check if we've reached COUNT limit
            if count and instance_count >= count:
                break
            
            # Check if current instance is in our target week
            if current >= week_start and current < week_end:
                instances.append(current)
            
            # If we've passed the week end and have at least one instance, stop
            if current > week_end and instances:
                break
            
            instance_count += 1
            
            # Calculate next occurrence based on frequency
            if freq == 'DAILY':
                current = current + timedelta(days=interval)
            elif freq == 'WEEKLY':
                current = current + timedelta(weeks=interval)
            elif freq == 'MONTHLY':
                # Simple monthly addition (doesn't handle complex cases)
                month = current.month + interval
                year = current.year
                while month > 12:
                    month -= 12
                    year += 1
                try:
                    current = current.replace(year=year, month=month)
                except ValueError:
                    # Handle day overflow (e.g., Jan 31 -> Feb 31 doesn't exist)
                    # Move to last day of month
                    if month == 2:
                        current = current.replace(year=year, month=month, day=28)
                    elif month in [4, 6, 9, 11]:
                        current = current.replace(year=year, month=month, day=30)
                    else:
                        current = current.replace(year=year, month=month, day=31)
            elif freq == 'YEARLY':
                current = current.replace(year=current.year + interval)
            else:
                # Unsupported frequency, treat as single event
                if week_start <= event_start < week_end:
                    instances = [event_start]
                break
        
        return instances
    
    def get_week_events(self, week_start: datetime) -> List[str]:
        """Get all events (including recurring instances) that occur within the specified week."""
        week_end = week_start + timedelta(days=7)
        week_events = []
        
        for event in self.events:
            # Check if this is a recurring event or a single event
            if 'RRULE' in event:
                # Get all instances of this recurring event in the week
                instances = self.get_recurring_instances(event, week_start, week_end)
                
                # Create a separate event for each instance
                for instance in instances:
                    # Create a non-recurring version of this event for this specific instance
                    single_event = self.create_single_event_from_recurring(event, instance)
                    week_events.append(single_event)
            else:
                # Single event - check if it's in the week
                dtstart_match = re.search(r'DTSTART[^:]*:(\d{8}T\d{6}Z?|\d{8})', event)
                if dtstart_match:
                    try:
                        date_str = dtstart_match.group(1)
                        if 'T' in date_str:
                            date_str_clean = date_str.replace('Z', '')
                            event_date = datetime.strptime(date_str_clean, '%Y%m%dT%H%M%S')
                        else:
                            event_date = datetime.strptime(date_str, '%Y%m%d')
                        
                        if week_start <= event_date < week_end:
                            week_events.append(event)
                    except ValueError:
                        continue
                    
        return week_events
    
    def create_single_event_from_recurring(self, recurring_event: str, instance_date: datetime) -> str:
        """Create a single event from a recurring event for a specific instance."""
        # Remove RRULE and related properties
        single_event = recurring_event
        
        # Remove recurrence-related properties
        patterns_to_remove = [
            r'RRULE:[^\r\n]+[\r\n]+',
            r'EXDATE[^:]*:[^\r\n]+[\r\n]+',
            r'RDATE[^:]*:[^\r\n]+[\r\n]+',
            r'EXRULE:[^\r\n]+[\r\n]+',
        ]
        
        for pattern in patterns_to_remove:
            single_event = re.sub(pattern, '', single_event)
        
        # Extract original DTSTART to get time information
        dtstart_match = re.search(r'DTSTART[^:]*:(\d{8}T\d{6}Z?|\d{8})', single_event)
        if dtstart_match:
            original_str = dtstart_match.group(1)
            
            if 'T' in original_str:
                # Has time component - preserve the time
                original_clean = original_str.replace('Z', '')
                original_dt = datetime.strptime(original_clean, '%Y%m%dT%H%M%S')
                
                # Combine instance date with original time
                new_dt = instance_date.replace(
                    hour=original_dt.hour,
                    minute=original_dt.minute,
                    second=original_dt.second
                )
                new_str = new_dt.strftime('%Y%m%dT%H%M%S')
                if original_str.endswith('Z'):
                    new_str += 'Z'
            else:
                # Date only
                new_str = instance_date.strftime('%Y%m%d')
            
            # Replace DTSTART
            single_event = re.sub(
                r'(DTSTART[^:]*:)\d{8}T\d{6}Z?|\d{8}',
                f'\\g<1>{new_str}',
                single_event
            )
            
            # Calculate and update DTEND if present
            dtend_match = re.search(r'DTEND[^:]*:(\d{8}T\d{6}Z?|\d{8})', single_event)
            if dtend_match:
                end_str = dtend_match.group(1)
                
                # Calculate duration from original event
                if 'T' in original_str and 'T' in end_str:
                    original_clean = original_str.replace('Z', '')
                    end_clean = end_str.replace('Z', '')
                    original_dt = datetime.strptime(original_clean, '%Y%m%dT%H%M%S')
                    original_end = datetime.strptime(end_clean, '%Y%m%dT%H%M%S')
                    duration = original_end - original_dt
                    
                    new_end = new_dt + duration
                    new_end_str = new_end.strftime('%Y%m%dT%H%M%S')
                    if end_str.endswith('Z'):
                        new_end_str += 'Z'
                elif 'T' not in original_str and 'T' not in end_str:
                    # Date only
                    original_dt = datetime.strptime(original_str, '%Y%m%d')
                    original_end = datetime.strptime(end_str, '%Y%m%d')
                    duration = original_end - original_dt
                    
                    new_end = instance_date + duration
                    new_end_str = new_end.strftime('%Y%m%d')
                else:
                    new_end_str = end_str  # Keep original if formats don't match
                
                # Replace DTEND
                single_event = re.sub(
                    r'(DTEND[^:]*:)\d{8}T\d{6}Z?|\d{8}',
                    f'\\g<1>{new_end_str}',
                    single_event
                )
        
        return single_event
    
    def copy_events_to_week(self, source_week: datetime, target_week: datetime) -> str:
        """Copy events from source week to target week."""
        # Get events from source week (including recurring event instances)
        source_events = self.get_week_events(source_week)
        
        if not source_events:
            print(f"No events found in source week starting {source_week.date()}")
            return self.create_empty_calendar()
            
        print(f"Found {len(source_events)} events (including recurring instances) in source week")
        
        # Calculate day difference between weeks
        day_diff = (target_week - source_week).days
        
        # Create modified events
        new_events = []
        for event in source_events:
            new_event = self.shift_event_dates(event, day_diff)
            new_events.append(new_event)
            
        # Create a new calendar with only the copied events
        new_calendar = self.create_calendar_with_events(new_events)
        
        return new_calendar
    
    def create_empty_calendar(self) -> str:
        """Create an empty calendar structure."""
        return """BEGIN:VCALENDAR
VERSION:2.0
PRODID:-//ICS Week Copier//EN
CALSCALE:GREGORIAN
METHOD:PUBLISH
END:VCALENDAR"""
    
    def create_calendar_with_events(self, events: List[str]) -> str:
        """Create a new calendar containing only the specified events."""
        # Extract calendar properties from original file if available
        header_match = re.search(r'BEGIN:VCALENDAR.*?(?=BEGIN:VEVENT)', self.content, re.DOTALL)
        
        if header_match:
            # Use the original calendar header (without events)
            header = header_match.group(0).strip()
        else:
            # Use a basic calendar header
            header = """BEGIN:VCALENDAR
VERSION:2.0
PRODID:-//ICS Week Copier//EN
CALSCALE:GREGORIAN
METHOD:PUBLISH"""
        
        # Build the new calendar
        calendar_parts = [header]
        calendar_parts.extend(events)
        calendar_parts.append("END:VCALENDAR")
        
        return '\n'.join(calendar_parts)
    
    def shift_event_dates(self, event: str, days: int) -> str:
        """Shift all dates in an event by the specified number of days."""
        modified_event = event
        
        # Update UID to make it unique
        uid_match = re.search(r'UID:([^\r\n]+)', event)
        if uid_match:
            old_uid = uid_match.group(1)
            timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
            new_uid = f"{old_uid}-copy-{timestamp}"
            modified_event = modified_event.replace(f'UID:{old_uid}', f'UID:{new_uid}')
        
        # Function to shift a date string
        def shift_date(date_str: str, days_to_shift: int) -> str:
            # Remove Z if present
            has_z = date_str.endswith('Z')
            date_str_clean = date_str.replace('Z', '')
            
            # Parse the date
            if 'T' in date_str_clean:
                old_date = datetime.strptime(date_str_clean, '%Y%m%dT%H%M%S')
                new_date = old_date + timedelta(days=days_to_shift)
                result = new_date.strftime('%Y%m%dT%H%M%S')
            else:
                old_date = datetime.strptime(date_str_clean, '%Y%m%d')
                new_date = old_date + timedelta(days=days_to_shift)
                result = new_date.strftime('%Y%m%d')
            
            # Add Z back if it was there
            if has_z:
                result += 'Z'
                
            return result
        
        # Replace DTSTART dates
        dtstart_pattern = r'(DTSTART[^:]*:)(\d{8}T\d{6}Z?|\d{8})'
        dtstart_matches = list(re.finditer(dtstart_pattern, modified_event))
        for match in reversed(dtstart_matches):
            old_date_str = match.group(2)
            new_date_str = shift_date(old_date_str, days)
            modified_event = (
                modified_event[:match.start()] +
                match.group(1) + new_date_str +
                modified_event[match.end():]
            )
        
        # Replace DTEND dates
        dtend_pattern = r'(DTEND[^:]*:)(\d{8}T\d{6}Z?|\d{8})'
        dtend_matches = list(re.finditer(dtend_pattern, modified_event))
        for match in reversed(dtend_matches):
            old_date_str = match.group(2)
            new_date_str = shift_date(old_date_str, days)
            modified_event = (
                modified_event[:match.start()] +
                match.group(1) + new_date_str +
                modified_event[match.end():]
            )
        
        # Replace DTSTAMP (update to current time)
        dtstamp_pattern = r'(DTSTAMP:)(\d{8}T\d{6}Z?)'
        now_stamp = datetime.now().strftime('%Y%m%dT%H%M%S') + 'Z'
        modified_event = re.sub(dtstamp_pattern, f'\\g<1>{now_stamp}', modified_event)
        
        # Replace RECURRENCE-ID if present
        recurid_pattern = r'(RECURRENCE-ID[^:]*:)(\d{8}T\d{6}Z?|\d{8})'
        recurid_matches = list(re.finditer(recurid_pattern, modified_event))
        for match in reversed(recurid_matches):
            old_date_str = match.group(2)
            new_date_str = shift_date(old_date_str, days)
            modified_event = (
                modified_event[:match.start()] +
                match.group(1) + new_date_str +
                modified_event[match.end():]
            )
        
        return modified_event
    
    def save_file(self, output_path: str, content: str):
        """Save the modified content to a new file."""
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(content)
            

def main():
    print("ICS Week Copier (with Recurring Event Support)")
    print("=" * 50)
    
    # Get input file
    input_file = input("Enter the path to your .ics file: ").strip()
    
    try:
        copier = ICSWeekCopier(input_file)
        copier.load_file()
        copier.parse_events()
        
        print(f"\nLoaded calendar with {len(copier.events)} event definitions")
        print("(Recurring events will be expanded to find instances in your selected week)")
        
        # Get source week
        print("\nSource Week (the week you want to copy FROM)")
        source_date_str = input("Enter the start date of the source week (YYYY-MM-DD): ").strip()
        source_week = datetime.strptime(source_date_str, '%Y-%m-%d')
        
        # Get target week
        print("\nTarget Week (the week you want to copy TO)")
        target_date_str = input("Enter the start date of the target week (YYYY-MM-DD): ").strip()
        target_week = datetime.strptime(target_date_str, '%Y-%m-%d')
        
        # Copy events
        new_content = copier.copy_events_to_week(source_week, target_week)
        
        # Save to new file
        output_file = input("\nEnter the output filename (or press Enter for 'copied_week.ics'): ").strip()
        if not output_file:
            output_file = "copied_week.ics"
            
        copier.save_file(output_file, new_content)
        print(f"\nSuccess! New calendar with copied events saved to: {output_file}")
        
        # Show summary
        source_events = copier.get_week_events(source_week)
        print(f"\nCreated new .ics file with {len(source_events)} events")
        print(f"Events copied from week of {source_week.date()} to week of {target_week.date()}")
        print("\nNote: Recurring events were expanded and converted to single instances.")
        
    except FileNotFoundError:
        print(f"Error: File '{input_file}' not found")
    except ValueError as e:
        print(f"Error: Invalid date format. Please use YYYY-MM-DD format")
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
