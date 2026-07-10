"""
Oracle Readiness Documentation Scraper - Main Entry Point

This script scrapes the Oracle SCM Readiness documentation website
and exports all navigation menu items and page content to Excel.

Usage:
    python main.py
"""

import logging
import sys
from playwright.sync_api import sync_playwright
from scraper import OracleReadinessScraper
from exporter import DataExporter

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('scraper.log'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


def main():
    """
    Main execution function
    """
    # Configuration
    BASE_URL = 'https://docs.oracle.com/en/cloud/saas/readiness/scm/26b/proc26b/toc.htm'
    OUTPUT_FILE = 'oracle_readiness_export.xlsx'
    HEADLESS = True  # Set to False for debugging, True for production
    
    logger.info("=" * 80)
    logger.info("Oracle Readiness Documentation Scraper")
    logger.info("=" * 80)
    logger.info(f"Target URL: {BASE_URL}")
    logger.info(f"Output file: {OUTPUT_FILE}")
    logger.info(f"Headless mode: {HEADLESS}")
    logger.info("=" * 80)
    
    try:
        # Initialize Playwright
        with sync_playwright() as p:
            logger.info("Launching browser...")
            
            # Launch browser (headless=False for debugging)
            browser = p.chromium.launch(headless=HEADLESS)
            
            # Create a new page
            page = browser.new_page()
            
            # Set viewport size
            page.set_viewport_size({"width": 1920, "height": 1080})
            
            # Initialize scraper
            scraper = OracleReadinessScraper(page, BASE_URL)
            
            # Navigate to the TOC page
            if not scraper.navigate_to_start_page():
                logger.error("Failed to navigate to start page. Exiting.")
                browser.close()
                return 1
            
            # Extract navigation structure
            logger.info("\n" + "=" * 80)
            logger.info("STEP 1: Extracting Navigation Structure")
            logger.info("=" * 80)
            nav_items = scraper.extract_navigation_structure()
            
            if not nav_items:
                logger.error("No navigation items found. Exiting.")
                browser.close()
                return 1
            
            logger.info(f"Found {len(nav_items)} navigation items")
            
            # Scrape all pages
            logger.info("\n" + "=" * 80)
            logger.info("STEP 2: Scraping Page Content")
            logger.info("=" * 80)
            
            # Save checkpoints every 10 pages
            checkpoint_interval = 10
            exporter = DataExporter(OUTPUT_FILE)
            
            for idx, item in enumerate(nav_items, 1):
                url = item['url']
                
                logger.info(f"\n--- Processing {idx}/{len(nav_items)} ---")
                logger.info(f"Title: {item['title']}")
                
                # Skip duplicates
                if url in scraper.visited_urls:
                    logger.info("Skipping - already visited")
                    continue
                
                scraper.visited_urls.add(url)
                
                # Scrape page content
                content = scraper.scrape_page_content(url, item['title'])
                
                # Handle new return format (dict with content and images)
                if content and isinstance(content, dict):
                    text_content = content.get('content', '')
                    images = content.get('images', [])
                    
                    # Format images info for Excel
                    images_summary = ''
                    if images:
                        images_summary = f"{len(images)} images: " + "; ".join([
                            f"{img['alt'] or 'No alt text'} ({img['filename']})" 
                            for img in images[:5]  # Limit to first 5 to avoid huge cells
                        ])
                        if len(images) > 5:
                            images_summary += f" ... and {len(images) - 5} more"
                else:
                    text_content = content or 'Failed to scrape'
                    images_summary = ''
                
                # Store result
                scraper.scraped_data.append({
                    'Level1': item['level1'],
                    'Level2': item['level2'],
                    'Level3': item['level3'],
                    'Title': item['title'],
                    'URL': url,
                    'Content': text_content,
                    'Images': images_summary
                })
                
                logger.info(f"Progress: {idx}/{len(nav_items)} ({idx/len(nav_items)*100:.1f}%)")
                
                # Save checkpoint
                if idx % checkpoint_interval == 0:
                    logger.info(f"Saving checkpoint at {idx} pages...")
                    exporter.export_to_excel(scraper.scraped_data, incremental=False)
            
            # Close browser
            browser.close()
            logger.info("Browser closed")
            
            # Display statistics
            logger.info("\n" + "=" * 80)
            logger.info("SCRAPING STATISTICS")
            logger.info("=" * 80)
            stats = scraper.get_statistics()
            for key, value in stats.items():
                logger.info(f"{key.replace('_', ' ').title()}: {value}")
            
            # Export to Excel
            logger.info("\n" + "=" * 80)
            logger.info("STEP 3: Exporting to Excel")
            logger.info("=" * 80)
            
            if exporter.export_to_excel(scraper.scraped_data):
                logger.info(f"✓ Successfully exported to {OUTPUT_FILE}")
            else:
                logger.error("✗ Failed to export data")
                return 1
            
            # Export failed URLs if any
            if scraper.failed_urls:
                logger.info("\n" + "=" * 80)
                logger.info("EXPORTING FAILED URLS")
                logger.info("=" * 80)
                exporter.export_failed_urls(scraper.failed_urls)
            
            logger.info("\n" + "=" * 80)
            logger.info("SCRAPING COMPLETE!")
            logger.info("=" * 80)
            logger.info(f"Total pages scraped: {len(scraper.scraped_data)}")
            logger.info(f"Failed pages: {len(scraper.failed_urls)}")
            logger.info(f"Output file: {OUTPUT_FILE}")
            logger.info("=" * 80)
            
            return 0
            
    except KeyboardInterrupt:
        logger.warning("\n\nScraping interrupted by user")
        logger.info("Attempting to save partial results...")
        
        try:
            if 'scraper' in locals() and scraper.scraped_data:
                exporter = DataExporter(OUTPUT_FILE)
                exporter.export_to_excel(scraper.scraped_data)
                logger.info(f"Partial results saved to {OUTPUT_FILE}")
        except Exception as e:
            logger.error(f"Failed to save partial results: {e}")
        
        return 1
        
    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)
        return 1


if __name__ == '__main__':
    sys.exit(main())
