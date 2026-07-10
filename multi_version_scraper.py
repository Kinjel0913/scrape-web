"""
Multi-Version Oracle Readiness Documentation Scraper

Reads an Excel file containing Oracle documentation URLs organized by version and category.
Scrapes all documentation for each version/category combination and outputs to separate Excel sheets.
"""

import logging
import openpyxl
from pathlib import Path
from datetime import datetime
from scraper import OracleReadinessScraper
from multi_sheet_exporter import MultiSheetExporter

# Configuration
INPUT_EXCEL = r"C:\Users\kinjel.mutha\Downloads\Versions.xlsx"
OUTPUT_FILE = "oracle_multi_version_export.xlsx"
IMAGES_DIR = "scraped_images"
HEADLESS = True
CHECKPOINT_INTERVAL = 10

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('multi_scraper.log'),
        logging.StreamHandler()
    ]
)

def read_excel_with_hyperlinks(file_path):
    """
    Read Excel file and extract URLs from hyperlinks.
    
    Returns:
        dict: {category: [(version, url), ...]}
    """
    wb = openpyxl.load_workbook(file_path)
    ws = wb.active
    
    # Get column headers (skip Version column)
    categories = []
    for col in range(2, ws.max_column + 1):
        category = ws.cell(1, col).value
        if category:
            categories.append(category)
    
    logging.info(f"Found categories: {categories}")
    
    # Extract URLs by category
    data_by_category = {cat: [] for cat in categories}
    
    for row in range(2, ws.max_row + 1):
        version = ws.cell(row, 1).value
        if not version:
            continue
            
        for col_idx, category in enumerate(categories, start=2):
            cell = ws.cell(row, col_idx)
            if cell.hyperlink:
                url = cell.hyperlink.target
                # Convert index.html to toc.htm for navigation
                toc_url = url.replace('index.html', 'toc.htm')
                data_by_category[category].append((version, toc_url))
                logging.info(f"Added {version} - {category}: {toc_url}")
    
    return data_by_category

def scrape_category(category_name, urls_with_versions, scraper, checkpoint_interval=10):
    """
    Scrape all versions for a single category.
    
    Args:
        category_name: Name of the category (e.g., "Inventory")
        urls_with_versions: List of (version, url) tuples
        scraper: OracleReadinessScraper instance
        checkpoint_interval: Save progress every N pages
        
    Returns:
        list: All scraped data with version information
    """
    all_data = []
    
    logging.info(f"\n{'='*80}")
    logging.info(f"CATEGORY: {category_name}")
    logging.info(f"Total versions to scrape: {len(urls_with_versions)}")
    logging.info(f"{'='*80}\n")
    
    for idx, (version, url) in enumerate(urls_with_versions, 1):
        logging.info(f"\n--- Scraping {category_name} - Version {version} ({idx}/{len(urls_with_versions)}) ---")
        logging.info(f"URL: {url}")
        
        try:
            # Navigate to TOC
            scraper.navigate_to_start_page(url)
            
            # Extract navigation structure
            nav_items = scraper.extract_navigation_structure()
            logging.info(f"Found {len(nav_items)} pages for {version}")
            
            # Scrape each page
            for page_idx, item in enumerate(nav_items, 1):
                logging.info(f"\n--- Processing {page_idx}/{len(nav_items)} ---")
                logging.info(f"Title: {item['title']}")
                logging.info(f"Scraping: {item['title']} ({item['url']})")
                
                try:
                    result = scraper.scrape_page_content(item['url'], item['title'])
                    
                    # Add version and category information
                    data_row = {
                        'Version': version,
                        'Category': category_name,
                        'Level1': item.get('level1', ''),
                        'Level2': item.get('level2', ''),
                        'Level3': item.get('level3', ''),
                        'Title': item['title'],
                        'URL': item['url'],
                        'Content': result['content'],
                        'Images': ', '.join([f"{img['alt']} ({img['filename']})" for img in result['images']])
                    }
                    
                    all_data.append(data_row)
                    
                    img_count = len(result['images'])
                    img_msg = f" and {img_count} images" if img_count > 0 else ""
                    logging.info(f"Successfully scraped {len(result['content'])} characters{img_msg}")
                    logging.info(f"Progress: {page_idx}/{len(nav_items)} ({page_idx/len(nav_items)*100:.1f}%)")
                    
                except Exception as e:
                    logging.error(f"Error scraping {item['url']}: {e}")
                    # Add failed entry with error
                    all_data.append({
                        'Version': version,
                        'Category': category_name,
                        'Level1': item.get('level1', ''),
                        'Level2': item.get('level2', ''),
                        'Level3': item.get('level3', ''),
                        'Title': item['title'],
                        'URL': item['url'],
                        'Content': f"ERROR: {str(e)}",
                        'Images': ''
                    })
            
            logging.info(f"\nCompleted {version} - Total pages: {len(nav_items)}")
            
        except Exception as e:
            logging.error(f"Error processing {category_name} - {version}: {e}")
    
    return all_data

def main():
    start_time = datetime.now()
    
    logging.info("="*80)
    logging.info("Multi-Version Oracle Readiness Documentation Scraper")
    logging.info("="*80)
    logging.info(f"Input Excel: {INPUT_EXCEL}")
    logging.info(f"Output file: {OUTPUT_FILE}")
    logging.info(f"Images directory: {IMAGES_DIR}")
    logging.info(f"Headless mode: {HEADLESS}")
    logging.info("="*80)
    
    try:
        # Read Excel file
        logging.info("\nSTEP 1: Reading Excel file...")
        data_by_category = read_excel_with_hyperlinks(INPUT_EXCEL)
        
        total_urls = sum(len(urls) for urls in data_by_category.values())
        logging.info(f"\nTotal URLs to scrape: {total_urls}")
        
        # Initialize scraper
        logging.info("\nSTEP 2: Initializing scraper...")
        scraper = OracleReadinessScraper(headless=HEADLESS, images_dir=IMAGES_DIR)
        
        # Scrape each category
        logging.info("\nSTEP 3: Scraping all categories...")
        all_category_data = {}
        
        for category, urls_with_versions in data_by_category.items():
            category_data = scrape_category(category, urls_with_versions, scraper, CHECKPOINT_INTERVAL)
            all_category_data[category] = category_data
            
            logging.info(f"\nCompleted {category}: {len(category_data)} total pages scraped")
        
        # Close browser
        scraper.close()
        
        # Export to Excel
        logging.info("\nSTEP 4: Exporting to Excel...")
        exporter = MultiSheetExporter(OUTPUT_FILE)
        exporter.export(all_category_data)
        
        # Summary
        end_time = datetime.now()
        duration = end_time - start_time
        
        logging.info("\n" + "="*80)
        logging.info("SCRAPING COMPLETE!")
        logging.info("="*80)
        for category, data in all_category_data.items():
            logging.info(f"{category}: {len(data)} pages")
        logging.info(f"\nTotal time: {duration}")
        logging.info(f"Output file: {OUTPUT_FILE}")
        logging.info("="*80)
        
    except KeyboardInterrupt:
        logging.warning("\n\nScraping interrupted by user")
        logging.info("Exiting...")
    except Exception as e:
        logging.error(f"Fatal error: {e}", exc_info=True)
        raise

if __name__ == "__main__":
    main()
