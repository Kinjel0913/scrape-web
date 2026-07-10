"""
Oracle Readiness Documentation Scraper
Handles recursive navigation traversal and content extraction
"""

import logging
import time
import re
import os
from typing import List, Dict, Optional
from playwright.sync_api import Page, TimeoutError as PlaywrightTimeout
from urllib.parse import urljoin, urlparse
import urllib.request
import hashlib

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class OracleReadinessScraper:
    """Scraper for Oracle Readiness documentation site"""
    
    def __init__(self, headless: bool = True, max_retries: int = 3, images_dir: str = 'scraped_images'):
        """
        Initialize the scraper
        
        Args:
            headless: Run browser in headless mode
            max_retries: Maximum number of retries for failed pages
            images_dir: Directory to save downloaded images
        """
        from playwright.sync_api import sync_playwright
        
        self.max_retries = max_retries
        self.visited_urls = set()
        self.scraped_data = []
        self.failed_urls = []
        
        # Create images directory
        self.images_dir = images_dir
        if not os.path.exists(self.images_dir):
            os.makedirs(self.images_dir)
            logger.info(f"Created images directory: {self.images_dir}")
        
        # Initialize browser
        self.playwright = sync_playwright().start()
        self.browser = self.playwright.chromium.launch(headless=headless)
        self.page = self.browser.new_page()
        logger.info("Browser initialized")
        
    def navigate_to_start_page(self, toc_url: str = None) -> bool:
        """
        Navigate to the starting TOC page
        
        Args:
            toc_url: URL of the TOC page to navigate to (if None, uses self.base_url)
        
        Returns:
            bool: True if navigation successful, False otherwise
        """
        try:
            url = toc_url if toc_url else self.base_url
            logger.info(f"Navigating to: {url}")
            # Use 'domcontentloaded' instead of 'networkidle' for faster loading
            self.page.goto(url, wait_until='domcontentloaded', timeout=60000)
            
            # Wait a bit for dynamic content
            time.sleep(2)
            
            # Wait for the navigation tree to load
            self.page.wait_for_selector('nav, .toc, [role="navigation"], body', timeout=15000)
            logger.info("Successfully loaded TOC page")
            
            # Store the base URL from the TOC for resolving relative URLs
            self.current_base_url = url.rsplit('/', 1)[0] + '/'
            return True
            
        except Exception as e:
            logger.error(f"Failed to navigate to start page: {e}")
            return False
    
    def expand_all_menus(self):
        """
        Expand all collapsed menu items in the navigation tree
        """
        try:
            logger.info("Expanding all navigation menus...")
            
            # Look for common expansion elements (buttons, arrows, etc.)
            expansion_selectors = [
                'button[aria-expanded="false"]',
                '.expand-button',
                '[class*="expand"]',
                '[class*="collapse"]',
                'summary'  # For <details> elements
            ]
            
            for selector in expansion_selectors:
                try:
                    elements = self.page.query_selector_all(selector)
                    for element in elements:
                        try:
                            if element.is_visible():
                                element.click()
                                time.sleep(0.2)  # Brief pause for animation
                        except:
                            continue
                except:
                    continue
            
            logger.info("Menu expansion complete")
            
        except Exception as e:
            logger.warning(f"Error during menu expansion: {e}")
    
    def extract_navigation_structure(self) -> List[Dict]:
        """
        Extract the complete navigation structure from the table of contents
        
        Returns:
            List of navigation items with hierarchy information
        """
        logger.info("Extracting navigation structure from TOC...")
        nav_items = []
        
        try:
            # Find all list items in the TOC - Oracle uses nested ul/li structure
            all_lists = self.page.query_selector_all('ul, ol')
            logger.info(f"Found {len(all_lists)} lists in the document")
            
            # Process the main content area list items
            all_links = self.page.query_selector_all('a[href]')
            logger.info(f"Found {len(all_links)} total links")
            
            # Track current hierarchy context
            current_level1 = ""
            current_level2 = ""
            
            for link in all_links:
                try:
                    href = link.get_attribute('href')
                    if not href:
                        continue
                    
                    # Get full URL
                    full_url = urljoin(self.current_base_url, href)
                    
                    # Strip URL anchors to avoid duplicates (same page, different sections)
                    if '#' in full_url:
                        full_url = full_url.split('#')[0]
                    
                    # Only include links from the same documentation directory
                    # e.g., if base is .../scm/24a/inv24a/, only include links from that path
                    parsed_base = urlparse(self.current_base_url)
                    parsed_full = urlparse(full_url)
                    
                    # Must be same domain and path must start with base path
                    base_path_dir = '/'.join(parsed_base.path.split('/')[:-1]) + '/'
                    if parsed_full.netloc != parsed_base.netloc:
                        continue
                    if not parsed_full.path.startswith(base_path_dir):
                        continue
                    
                    # Additional check: must be an HTML/HTM file (not external redirects)
                    if not (full_url.endswith('.html') or full_url.endswith('.htm')):
                        continue
                    
                    # Skip anchor-only links
                    if href.startswith('#'):
                        continue
                    
                    # Skip the TOC page itself
                    if 'toc.htm' in full_url:
                        continue
                    
                    # Get link text
                    title = link.inner_text().strip()
                    if not title or len(title) < 3:
                        continue
                    
                    # Determine hierarchy by analyzing parent elements
                    parent_li = link.evaluate_handle('el => el.closest("li")')
                    if not parent_li:
                        continue
                    
                    # Count nesting level by counting parent ul/ol elements
                    nesting_level = parent_li.evaluate('''li => {
                        let level = 0;
                        let current = li.parentElement;
                        while (current && level < 10) {
                            if (current.tagName === 'UL' || current.tagName === 'OL') {
                                level++;
                            }
                            current = current.parentElement;
                        }
                        return level;
                    }''')
                    
                    # Assign to hierarchy levels
                    if nesting_level == 1:
                        # Top level
                        current_level1 = title
                        current_level2 = ""
                        level1, level2, level3 = title, "", ""
                    elif nesting_level == 2:
                        # Second level
                        current_level2 = title
                        level1, level2, level3 = current_level1, title, ""
                    elif nesting_level >= 3:
                        # Third level or deeper
                        level1, level2, level3 = current_level1, current_level2, title
                    else:
                        # Default case
                        level1, level2, level3 = title, "", ""
                    
                    nav_items.append({
                        'level1': level1,
                        'level2': level2,
                        'level3': level3,
                        'title': title,
                        'url': full_url
                    })
                    
                except Exception as e:
                    logger.debug(f"Error processing link: {e}")
                    continue
            
            # Remove duplicates based on URL
            seen_urls = set()
            unique_items = []
            for item in nav_items:
                if item['url'] not in seen_urls:
                    seen_urls.add(item['url'])
                    unique_items.append(item)
            
            logger.info(f"Extracted {len(unique_items)} unique navigation items")
            return unique_items
            
        except Exception as e:
            logger.error(f"Error extracting navigation structure: {e}")
            return []
    
    def _determine_hierarchy(self, element) -> Dict[str, str]:
        """
        Determine the hierarchical level of a navigation element
        
        Args:
            element: Playwright element handle
            
        Returns:
            Dictionary with level1, level2, level3 values
        """
        hierarchy = {'level1': '', 'level2': '', 'level3': ''}
        
        try:
            # Try to find parent list items to determine nesting
            parent_count = 0
            current = element
            
            # Walk up the DOM tree counting nested list levels
            for _ in range(10):  # Max depth check
                try:
                    parent = current.evaluate_handle('el => el.parentElement')
                    if not parent:
                        break
                    
                    parent_tag = parent.evaluate('el => el.tagName')
                    parent_class = parent.evaluate('el => el.className || ""')
                    
                    # Check if this is a list container
                    if parent_tag and parent_tag.lower() in ['ul', 'ol']:
                        parent_count += 1
                    
                    # Check for specific Oracle doc structure
                    if 'toc' in parent_class.lower() or 'nav' in parent_class.lower():
                        break
                    
                    current = parent
                    
                except:
                    break
            
            # Get parent headings or section titles
            parent_text = self._get_parent_section_title(element)
            
            # Assign to hierarchy levels based on nesting
            if parent_count == 0:
                hierarchy['level1'] = parent_text or 'Root'
            elif parent_count == 1:
                hierarchy['level1'] = parent_text or 'Root'
                hierarchy['level2'] = element.inner_text().strip()
            else:
                hierarchy['level1'] = parent_text or 'Root'
                hierarchy['level2'] = 'Section'
                hierarchy['level3'] = element.inner_text().strip()
            
        except Exception as e:
            logger.debug(f"Error determining hierarchy: {e}")
        
        return hierarchy
    
    def _get_parent_section_title(self, element) -> str:
        """
        Get the title of the parent section
        
        Args:
            element: Playwright element handle
            
        Returns:
            Parent section title or empty string
        """
        try:
            # Try to find a parent heading or strong text
            parent = element.evaluate_handle('''el => {
                let current = el.parentElement;
                while (current) {
                    let heading = current.querySelector('h1, h2, h3, h4, strong');
                    if (heading) return heading;
                    current = current.parentElement;
                    if (current.tagName === 'BODY') break;
                }
                return null;
            }''')
            
            if parent:
                return parent.inner_text().strip()
                
        except:
            pass
        
        return ''
    
    def scrape_page_content(self, url: str, title: str) -> Optional[str]:
        """
        Navigate to a page and extract its content
        
        Args:
            url: URL to scrape
            title: Page title for logging
            
        Returns:
            Extracted and cleaned page content or None
        """
        for attempt in range(self.max_retries):
            try:
                logger.info(f"Scraping: {title} ({url})")
                
                # Navigate to the page with faster load strategy
                self.page.goto(url, wait_until='domcontentloaded', timeout=60000)
                
                # Wait for content to fully load - Oracle pages need more time
                time.sleep(3)  # Increased wait time for dynamic content
                
                # For Oracle docs, just get the body content directly
                # The body contains all the main content without navigation clutter
                try:
                    content_element = self.page.query_selector('body')
                    if not content_element:
                        logger.warning(f"No body element found for {url}")
                        return None
                    
                    # Extract text content
                    raw_content = content_element.inner_text()
                    
                    if not raw_content or len(raw_content.strip()) < 50:
                        logger.warning(f"Insufficient content found for {url}")
                        return None
                    
                    # Extract and download images
                    images_info = self._extract_and_download_images(url, title)
                        
                except Exception as e:
                    logger.warning(f"Error extracting content from {url}: {e}")
                    return None
                
                # Clean the content
                cleaned_content = self._clean_content(raw_content)
                
                # Store images info for this URL
                if images_info:
                    logger.info(f"Successfully scraped {len(cleaned_content)} characters and {len(images_info)} images")
                else:
                    logger.info(f"Successfully scraped {len(cleaned_content)} characters")
                
                return {'content': cleaned_content, 'images': images_info}
                
            except PlaywrightTimeout:
                logger.warning(f"Timeout on attempt {attempt + 1}/{self.max_retries} for {url}")
                if attempt < self.max_retries - 1:
                    time.sleep(2)
                    continue
                else:
                    self.failed_urls.append({'url': url, 'title': title, 'error': 'Timeout'})
                    return None
                    
            except Exception as e:
                logger.error(f"Error scraping {url} on attempt {attempt + 1}: {e}")
                if attempt < self.max_retries - 1:
                    time.sleep(2)
                    continue
                else:
                    self.failed_urls.append({'url': url, 'title': title, 'error': str(e)})
                    return None
        
        return None
    
    def _clean_content(self, text: str) -> str:
        """
        Clean extracted text content by removing navigation, headers, and footers
        
        Args:
            text: Raw text content
            
        Returns:
            Cleaned text
        """
        if not text:
            return ''
        
        # Remove common Oracle documentation navigation headers
        # These appear at the start of most pages
        header_patterns = [
            r'Skip to Content\s+Skip to Search.*?(?:Oracle Fusion Cloud|Cloud Applications).*?What\'s New',
            r'Skip to Content\s+Skip to Search.*?(?:Procurement|Inventory|PLM|Order Management)',
            r'Home\s+Help Center.*?(?:Readiness|SCM|Cloud)',
            r'Skip to Content.*?Cloud/',
        ]
        
        for pattern in header_patterns:
            text = re.sub(pattern, '', text, flags=re.DOTALL | re.IGNORECASE)
        
        # Remove common Oracle documentation footers
        # These appear at the end of most pages
        footer_patterns = [
            r'Previous Page\s+Next Page.*$',
            r'On This Page.*?Ad Choices.*$',
            r'© Oracle\s+About Oracle.*?Ad Choices.*$',
            r'Terms of Use & Privacy.*?Ad Choices.*$',
        ]
        
        for pattern in footer_patterns:
            text = re.sub(pattern, '', text, flags=re.DOTALL | re.IGNORECASE)
        
        # Remove excessive whitespace
        text = re.sub(r'[ \t]+', ' ', text)
        
        # Remove excessive line breaks (more than 2 consecutive)
        text = re.sub(r'\n{3,}', '\n\n', text)
        
        # Remove leading/trailing whitespace from each line
        lines = [line.strip() for line in text.split('\n')]
        text = '\n'.join(lines)
        
        # Remove empty lines at start and end
        text = text.strip()
        
        return text
    
    def _extract_and_download_images(self, page_url: str, page_title: str) -> List[Dict]:
        """
        Extract all images from the current page and download them
        
        Args:
            page_url: URL of the page being scraped
            page_title: Title of the page for organizing images
            
        Returns:
            List of dictionaries with image information
        """
        images_info = []
        
        try:
            # Find all image elements
            img_elements = self.page.query_selector_all('img')
            
            for idx, img in enumerate(img_elements, 1):
                try:
                    src = img.get_attribute('src')
                    if not src:
                        continue
                    
                    # Get full image URL
                    img_url = urljoin(page_url, src)
                    
                    # Skip data URIs and small icons
                    if img_url.startswith('data:') or 'icon' in img_url.lower():
                        continue
                    
                    # Get alt text
                    alt_text = img.get_attribute('alt') or ''
                    
                    # Create a safe filename
                    url_hash = hashlib.md5(img_url.encode()).hexdigest()[:8]
                    safe_title = re.sub(r'[^a-zA-Z0-9]', '_', page_title)[:50]
                    ext = os.path.splitext(urlparse(img_url).path)[1] or '.png'
                    filename = f"{safe_title}_{idx}_{url_hash}{ext}"
                    filepath = os.path.join(self.images_dir, filename)
                    
                    # Download image
                    try:
                        urllib.request.urlretrieve(img_url, filepath)
                        logger.debug(f"Downloaded image: {filename}")
                        
                        images_info.append({
                            'url': img_url,
                            'alt': alt_text,
                            'filename': filename,
                            'filepath': filepath
                        })
                    except Exception as e:
                        logger.debug(f"Failed to download image {img_url}: {e}")
                        # Still record the image info even if download fails
                        images_info.append({
                            'url': img_url,
                            'alt': alt_text,
                            'filename': 'Download failed',
                            'filepath': ''
                        })
                        
                except Exception as e:
                    logger.debug(f"Error processing image: {e}")
                    continue
            
            return images_info
            
        except Exception as e:
            logger.warning(f"Error extracting images: {e}")
            return []
    
    def scrape_all_pages(self, nav_items: List[Dict]) -> List[Dict]:
        """
        Scrape content from all navigation items
        
        Args:
            nav_items: List of navigation items to scrape
            
        Returns:
            List of dictionaries with scraped data
        """
        total = len(nav_items)
        logger.info(f"Starting to scrape {total} pages...")
        
        for idx, item in enumerate(nav_items, 1):
            url = item['url']
            
            # Skip if already visited
            if url in self.visited_urls:
                logger.debug(f"Skipping duplicate URL: {url}")
                continue
            
            # Mark as visited
            self.visited_urls.add(url)
            
            # Scrape the page content
            content = self.scrape_page_content(url, item['title'])
            
            # Store the result
            self.scraped_data.append({
                'Level1': item['level1'],
                'Level2': item['level2'],
                'Level3': item['level3'],
                'Title': item['title'],
                'URL': url,
                'Content': content or 'Failed to scrape'
            })
            
            # Log progress
            logger.info(f"Progress: {idx}/{total} pages scraped ({idx/total*100:.1f}%)")
            
            # Brief pause between requests
            time.sleep(0.5)
        
        logger.info(f"Scraping complete! Successfully scraped {len(self.scraped_data)} pages")
        logger.info(f"Failed URLs: {len(self.failed_urls)}")
        
        return self.scraped_data
    
    def get_statistics(self) -> Dict:
        """
        Get scraping statistics
        
        Returns:
            Dictionary with statistics
        """
        return {
            'total_pages_scraped': len(self.scraped_data),
            'unique_urls_visited': len(self.visited_urls),
            'failed_pages': len(self.failed_urls),
            'success_rate': f"{(len(self.scraped_data) - len(self.failed_urls)) / max(len(self.scraped_data), 1) * 100:.1f}%"
        }
    
    def close(self):
        """Close the browser and cleanup resources"""
        try:
            if hasattr(self, 'page') and self.page:
                self.page.close()
            if hasattr(self, 'browser') and self.browser:
                self.browser.close()
            if hasattr(self, 'playwright') and self.playwright:
                self.playwright.stop()
            logger.info("Browser closed")
        except Exception as e:
            logger.error(f"Error closing browser: {e}")
