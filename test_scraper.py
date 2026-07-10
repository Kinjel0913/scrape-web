"""
Test script to verify the multi-version scraper works correctly
Tests with a single version (24A Inventory) before running full scrape
"""

import logging
from scraper import OracleReadinessScraper
from multi_sheet_exporter import MultiSheetExporter

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

def test_single_scrape():
    """Test scraping a single documentation set"""
    
    # Test with 24A Inventory
    test_url = "https://docs.oracle.com/en/cloud/saas/readiness/scm/24a/inv24a/toc.htm"
    
    print("="*80)
    print("TESTING MULTI-VERSION SCRAPER")
    print("="*80)
    print(f"Test URL: {test_url}")
    print(f"Category: Inventory")
    print(f"Version: 24A")
    print("="*80)
    
    try:
        # Initialize scraper
        print("\n1. Initializing scraper...")
        scraper = OracleReadinessScraper(headless=False, images_dir="test_images")
        
        # Navigate to TOC
        print("\n2. Navigating to TOC...")
        if not scraper.navigate_to_start_page(test_url):
            print("ERROR: Failed to navigate to TOC")
            return False
        
        # Extract navigation
        print("\n3. Extracting navigation structure...")
        nav_items = scraper.extract_navigation_structure()
        print(f"Found {len(nav_items)} navigation items")
        
        if len(nav_items) == 0:
            print("ERROR: No navigation items found")
            return False
        
        # Show first 5 items
        print("\nFirst 5 navigation items:")
        for i, item in enumerate(nav_items[:5], 1):
            print(f"  {i}. {item['title']}")
            print(f"     Level1: {item['level1']}, Level2: {item['level2']}, Level3: {item['level3']}")
            print(f"     URL: {item['url']}")
        
        # Scrape first 3 pages only
        print("\n4. Scraping first 3 pages (test)...")
        test_data = []
        for i, item in enumerate(nav_items[:3], 1):
            print(f"\n  Scraping {i}/3: {item['title']}")
            result = scraper.scrape_page_content(item['url'], item['title'])
            
            row = {
                'Version': '24A',
                'Category': 'Inventory',
                'Level1': item['level1'],
                'Level2': item['level2'],
                'Level3': item['level3'],
                'Title': item['title'],
                'URL': item['url'],
                'Content': result['content'],
                'Images': ', '.join([f"{img['alt']} ({img['filename']})" for img in result['images']])
            }
            test_data.append(row)
            print(f"    Content: {len(result['content'])} chars, {len(result['images'])} images")
        
        # Close browser
        scraper.close()
        
        # Test export
        print("\n5. Testing Excel export...")
        exporter = MultiSheetExporter("test_output.xlsx")
        exporter.export({"Inventory": test_data})
        
        print("\n" + "="*80)
        print("TEST SUCCESSFUL!")
        print("="*80)
        print(f"- Scraped {len(test_data)} pages successfully")
        print(f"- Output file: test_output.xlsx")
        print(f"- Test images: test_images/")
        print("\nReview the test_output.xlsx file to verify structure.")
        print("If everything looks good, run: python multi_version_scraper.py")
        print("="*80)
        
        return True
        
    except Exception as e:
        print(f"\nERROR: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = test_single_scrape()
    exit(0 if success else 1)
