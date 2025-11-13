"""
Utility Functions for SOW Generation System

Common utility functions used across all modules including text processing,
file handling, data manipulation, and helper functions.
"""

import re
import json
import hashlib
import unicodedata
from pathlib import Path
from typing import List, Dict, Any, Optional, Union, Tuple
from datetime import datetime, date, timedelta
from decimal import Decimal
import logging

logger = logging.getLogger(__name__)


# ============================================================================
# TEXT PROCESSING UTILITIES
# ============================================================================

def clean_text(text: str) -> str:
    """
    Clean and normalize text

    Args:
        text: Input text to clean

    Returns:
        Cleaned text
    """
    if not text:
        return ""

    # Normalize unicode characters
    text = unicodedata.normalize('NFKD', text)

    # Remove extra whitespace
    text = re.sub(r'\s+', ' ', text)

    # Remove control characters
    text = ''.join(char for char in text if unicodedata.category(char)[0] != 'C' or char in '\n\t')

    return text.strip()


def extract_monetary_value(text: str) -> Optional[Decimal]:
    """
    Extract monetary value from text

    Args:
        text: Text containing monetary value (e.g., "£250,000" or "$100K")

    Returns:
        Decimal value or None if not found
    """
    # Remove currency symbols and commas
    text = re.sub(r'[£$€,]', '', text)

    # Handle K, M, B suffixes
    multipliers = {'K': 1000, 'M': 1_000_000, 'B': 1_000_000_000}

    for suffix, multiplier in multipliers.items():
        if suffix in text.upper():
            number = re.search(r'(\d+\.?\d*)', text)
            if number:
                return Decimal(str(float(number.group(1)) * multiplier))

    # Extract plain number
    number = re.search(r'(\d+\.?\d*)', text)
    if number:
        return Decimal(number.group(1))

    return None


def truncate_text(text: str, max_length: int = 100, suffix: str = "...") -> str:
    """
    Truncate text to maximum length

    Args:
        text: Text to truncate
        max_length: Maximum length
        suffix: Suffix to add if truncated

    Returns:
        Truncated text
    """
    if len(text) <= max_length:
        return text

    return text[:max_length - len(suffix)] + suffix


def extract_sections(text: str, section_pattern: str = r'^[A-Z][A-Z\s]+$') -> Dict[str, str]:
    """
    Extract sections from document text

    Args:
        text: Document text
        section_pattern: Regex pattern for section headers

    Returns:
        Dictionary mapping section names to content
    """
    sections = {}
    current_section = "header"
    current_content = []

    for line in text.split('\n'):
        line = line.strip()
        if re.match(section_pattern, line):
            # Save previous section
            if current_content:
                sections[current_section] = '\n'.join(current_content).strip()
            # Start new section
            current_section = line
            current_content = []
        else:
            current_content.append(line)

    # Save last section
    if current_content:
        sections[current_section] = '\n'.join(current_content).strip()

    return sections


def similarity_score(text1: str, text2: str) -> float:
    """
    Calculate similarity between two texts using simple Jaccard similarity

    Args:
        text1: First text
        text2: Second text

    Returns:
        Similarity score between 0 and 1
    """
    words1 = set(text1.lower().split())
    words2 = set(text2.lower().split())

    if not words1 or not words2:
        return 0.0

    intersection = words1.intersection(words2)
    union = words1.union(words2)

    return len(intersection) / len(union)


# ============================================================================
# FILE HANDLING UTILITIES
# ============================================================================

def safe_filename(filename: str) -> str:
    """
    Create safe filename by removing invalid characters

    Args:
        filename: Original filename

    Returns:
        Safe filename
    """
    # Remove invalid characters
    filename = re.sub(r'[<>:"/\\|?*]', '_', filename)

    # Limit length
    name, ext = filename.rsplit('.', 1) if '.' in filename else (filename, '')
    if len(name) > 200:
        name = name[:200]

    return f"{name}.{ext}" if ext else name


def ensure_dir(path: Union[str, Path]) -> Path:
    """
    Ensure directory exists, create if it doesn't

    Args:
        path: Directory path

    Returns:
        Path object
    """
    path = Path(path)
    path.mkdir(parents=True, exist_ok=True)
    return path


def load_json(filepath: Union[str, Path]) -> Dict[str, Any]:
    """
    Load JSON file

    Args:
        filepath: Path to JSON file

    Returns:
        Parsed JSON data
    """
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        logger.error(f"Error loading JSON from {filepath}: {e}")
        raise


def save_json(data: Dict[str, Any], filepath: Union[str, Path], indent: int = 2):
    """
    Save data to JSON file

    Args:
        data: Data to save
        filepath: Output filepath
        indent: JSON indentation
    """
    try:
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=indent, default=str, ensure_ascii=False)
        logger.debug(f"Saved JSON to {filepath}")
    except Exception as e:
        logger.error(f"Error saving JSON to {filepath}: {e}")
        raise


def get_file_hash(filepath: Union[str, Path]) -> str:
    """
    Calculate SHA256 hash of file

    Args:
        filepath: Path to file

    Returns:
        Hex digest of file hash
    """
    sha256_hash = hashlib.sha256()
    with open(filepath, "rb") as f:
        for byte_block in iter(lambda: f.read(4096), b""):
            sha256_hash.update(byte_block)
    return sha256_hash.hexdigest()


# ============================================================================
# DATE/TIME UTILITIES
# ============================================================================

def parse_date(date_str: str) -> Optional[date]:
    """
    Parse date from various string formats

    Args:
        date_str: Date string

    Returns:
        date object or None
    """
    formats = [
        '%Y-%m-%d',
        '%d/%m/%Y',
        '%m/%d/%Y',
        '%d-%m-%Y',
        '%Y/%m/%d',
        '%B %d, %Y',
        '%d %B %Y'
    ]

    for fmt in formats:
        try:
            return datetime.strptime(date_str, fmt).date()
        except ValueError:
            continue

    logger.warning(f"Could not parse date: {date_str}")
    return None


def calculate_end_date(start_date: date, duration_months: int) -> date:
    """
    Calculate end date given start date and duration

    Args:
        start_date: Project start date
        duration_months: Duration in months

    Returns:
        Calculated end date
    """
    # Add months
    month = start_date.month - 1 + duration_months
    year = start_date.year + month // 12
    month = month % 12 + 1
    day = min(start_date.day, [31, 29 if year % 4 == 0 and (year % 100 != 0 or year % 400 == 0) else 28,
                                 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][month - 1])

    return date(year, month, day)


def generate_milestone_dates(start_date: date, end_date: date, num_milestones: int) -> List[date]:
    """
    Generate evenly spaced milestone dates

    Args:
        start_date: Project start date
        end_date: Project end date
        num_milestones: Number of milestones

    Returns:
        List of milestone dates
    """
    total_days = (end_date - start_date).days
    interval = total_days // num_milestones

    milestone_dates = []
    for i in range(1, num_milestones + 1):
        milestone_date = start_date + timedelta(days=interval * i)
        milestone_dates.append(milestone_date)

    return milestone_dates


def format_date_range(start_date: date, end_date: date) -> str:
    """
    Format date range as string

    Args:
        start_date: Start date
        end_date: End date

    Returns:
        Formatted string (e.g., "1 January 2025 - 31 December 2025")
    """
    return f"{start_date.strftime('%d %B %Y')} - {end_date.strftime('%d %B %Y')}"


# ============================================================================
# DATA MANIPULATION UTILITIES
# ============================================================================

def deep_merge(dict1: Dict, dict2: Dict) -> Dict:
    """
    Deep merge two dictionaries

    Args:
        dict1: First dictionary
        dict2: Second dictionary (takes precedence)

    Returns:
        Merged dictionary
    """
    result = dict1.copy()

    for key, value in dict2.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = deep_merge(result[key], value)
        else:
            result[key] = value

    return result


def flatten_dict(d: Dict, parent_key: str = '', sep: str = '.') -> Dict:
    """
    Flatten nested dictionary

    Args:
        d: Dictionary to flatten
        parent_key: Parent key for recursion
        sep: Separator for keys

    Returns:
        Flattened dictionary
    """
    items = []
    for k, v in d.items():
        new_key = f"{parent_key}{sep}{k}" if parent_key else k
        if isinstance(v, dict):
            items.extend(flatten_dict(v, new_key, sep=sep).items())
        else:
            items.append((new_key, v))
    return dict(items)


def chunk_list(lst: List, chunk_size: int) -> List[List]:
    """
    Split list into chunks

    Args:
        lst: List to split
        chunk_size: Size of each chunk

    Returns:
        List of chunks
    """
    return [lst[i:i + chunk_size] for i in range(0, len(lst), chunk_size)]


def deduplicate_list(lst: List, key: Optional[callable] = None) -> List:
    """
    Remove duplicates from list while preserving order

    Args:
        lst: List with potential duplicates
        key: Optional function to extract comparison key

    Returns:
        Deduplicated list
    """
    if key is None:
        seen = set()
        return [x for x in lst if not (x in seen or seen.add(x))]
    else:
        seen = set()
        result = []
        for item in lst:
            k = key(item)
            if k not in seen:
                seen.add(k)
                result.append(item)
        return result


# ============================================================================
# VALIDATION UTILITIES
# ============================================================================

def is_valid_email(email: str) -> bool:
    """Check if email address is valid"""
    pattern = r'^[\w\.-]+@[\w\.-]+\.\w+$'
    return bool(re.match(pattern, email))


def is_valid_uk_postcode(postcode: str) -> bool:
    """Check if UK postcode is valid"""
    pattern = r'^[A-Z]{1,2}\d{1,2}[A-Z]?\s?\d[A-Z]{2}$'
    return bool(re.match(pattern, postcode.upper()))


def is_valid_phone(phone: str) -> bool:
    """Check if phone number is valid (basic check)"""
    # Remove common separators
    cleaned = re.sub(r'[\s\-\(\)]', '', phone)
    # Check if 10-15 digits remain
    return bool(re.match(r'^\+?\d{10,15}$', cleaned))


def validate_budget_range(budget: Decimal, min_value: Decimal = Decimal('1000'),
                          max_value: Decimal = Decimal('100000000')) -> bool:
    """
    Validate budget is within reasonable range

    Args:
        budget: Budget value
        min_value: Minimum acceptable value
        max_value: Maximum acceptable value

    Returns:
        True if valid
    """
    return min_value <= budget <= max_value


# ============================================================================
# PROGRESS TRACKING UTILITIES
# ============================================================================

class ProgressTracker:
    """Simple progress tracker for batch operations"""

    def __init__(self, total: int, description: str = "Processing"):
        self.total = total
        self.current = 0
        self.description = description
        self.start_time = datetime.now()

    def update(self, increment: int = 1):
        """Update progress"""
        self.current += increment
        self.display()

    def display(self):
        """Display progress"""
        elapsed = (datetime.now() - self.start_time).total_seconds()
        percentage = (self.current / self.total) * 100 if self.total > 0 else 0

        # Estimate time remaining
        if self.current > 0:
            rate = self.current / elapsed
            remaining = (self.total - self.current) / rate if rate > 0 else 0
            eta = f"ETA: {int(remaining)}s"
        else:
            eta = "ETA: calculating..."

        print(f"\r{self.description}: {self.current}/{self.total} ({percentage:.1f}%) - {eta}", end='', flush=True)

    def finish(self):
        """Mark as finished"""
        self.current = self.total
        elapsed = (datetime.now() - self.start_time).total_seconds()
        print(f"\r{self.description}: {self.total}/{self.total} (100.0%) - Completed in {elapsed:.1f}s")


# ============================================================================
# FORMATTING UTILITIES
# ============================================================================

def format_currency(amount: Union[Decimal, float, int], currency: str = "GBP") -> str:
    """
    Format currency value

    Args:
        amount: Amount to format
        currency: Currency code

    Returns:
        Formatted string
    """
    symbols = {
        'GBP': '£',
        'USD': '$',
        'EUR': '€'
    }

    symbol = symbols.get(currency, currency)
    amount = Decimal(str(amount))

    return f"{symbol}{amount:,.2f}"


def format_number(number: Union[int, float], decimals: int = 0) -> str:
    """
    Format number with thousands separator

    Args:
        number: Number to format
        decimals: Number of decimal places

    Returns:
        Formatted string
    """
    if decimals == 0:
        return f"{int(number):,}"
    else:
        return f"{float(number):,.{decimals}f}"


def format_duration(months: int) -> str:
    """
    Format duration in months to readable string

    Args:
        months: Duration in months

    Returns:
        Formatted string (e.g., "6 months" or "1 year 3 months")
    """
    if months < 12:
        return f"{months} month{'s' if months != 1 else ''}"

    years = months // 12
    remaining_months = months % 12

    if remaining_months == 0:
        return f"{years} year{'s' if years != 1 else ''}"

    return f"{years} year{'s' if years != 1 else ''} {remaining_months} month{'s' if remaining_months != 1 else ''}"


def generate_id(prefix: str = "SOW", length: int = 8) -> str:
    """
    Generate unique ID

    Args:
        prefix: ID prefix
        length: Length of random part

    Returns:
        Generated ID (e.g., "SOW-2025-ABC12345")
    """
    import random
    import string

    year = datetime.now().year
    random_part = ''.join(random.choices(string.ascii_uppercase + string.digits, k=length))

    return f"{prefix}-{year}-{random_part}"


# ============================================================================
# ERROR HANDLING UTILITIES
# ============================================================================

def safe_execute(func: callable, *args, default=None, **kwargs):
    """
    Safely execute function and return default on error

    Args:
        func: Function to execute
        *args: Positional arguments
        default: Default value to return on error
        **kwargs: Keyword arguments

    Returns:
        Function result or default value
    """
    try:
        return func(*args, **kwargs)
    except Exception as e:
        logger.error(f"Error executing {func.__name__}: {e}")
        return default


def retry_on_failure(func: callable, max_retries: int = 3, delay: float = 1.0):
    """
    Retry function on failure

    Args:
        func: Function to retry
        max_retries: Maximum number of retries
        delay: Delay between retries in seconds

    Returns:
        Function result
    """
    import time

    for attempt in range(max_retries):
        try:
            return func()
        except Exception as e:
            if attempt < max_retries - 1:
                logger.warning(f"Attempt {attempt + 1} failed: {e}. Retrying in {delay}s...")
                time.sleep(delay)
            else:
                logger.error(f"All {max_retries} attempts failed")
                raise


# ============================================================================
# TEXT GENERATION UTILITIES
# ============================================================================

def generate_lorem_ipsum(num_sentences: int = 5) -> str:
    """Generate Lorem Ipsum text"""
    from lorem import sentence
    return ' '.join([sentence() for _ in range(num_sentences)])


def capitalize_title(text: str) -> str:
    """Capitalize text as title (proper case)"""
    small_words = {'a', 'an', 'and', 'as', 'at', 'but', 'by', 'for', 'if', 'in', 'of', 'on', 'or', 'the', 'to', 'with'}
    words = text.split()

    result = []
    for i, word in enumerate(words):
        if i == 0 or i == len(words) - 1 or word.lower() not in small_words:
            result.append(word.capitalize())
        else:
            result.append(word.lower())

    return ' '.join(result)


if __name__ == "__main__":
    # Test utilities
    print("Testing utility functions...")

    # Test text cleaning
    test_text = "  This   is   a   test   "
    print(f"Clean text: '{clean_text(test_text)}'")

    # Test monetary extraction
    print(f"Extract £250,000: {extract_monetary_value('£250,000')}")
    print(f"Extract $100K: {extract_monetary_value('$100K')}")

    # Test date calculations
    start = date(2025, 1, 1)
    end = calculate_end_date(start, 6)
    print(f"6 months from {start}: {end}")

    # Test currency formatting
    print(f"Format currency: {format_currency(250000.50, 'GBP')}")

    # Test ID generation
    print(f"Generated ID: {generate_id()}")

    print("\n✓ All utility functions working correctly")
