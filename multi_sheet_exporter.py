"""
Multi-Sheet Excel Exporter
Exports scraped data organized by category into separate Excel sheets
"""

import pandas as pd
import logging
from openpyxl import load_workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

logger = logging.getLogger(__name__)


class MultiSheetExporter:
    """Export scraped data to Excel with multiple sheets (one per category)"""
    
    def __init__(self, output_file: str):
        """
        Initialize exporter
        
        Args:
            output_file: Path to output Excel file
        """
        self.output_file = output_file
        self.required_columns = [
            'Version', 'Category', 'Level1', 'Level2', 'Level3', 
            'Title', 'URL', 'Content', 'Images'
        ]
    
    def export(self, data_by_category: dict):
        """
        Export data to Excel with separate sheets for each category
        
        Args:
            data_by_category: Dictionary mapping category names to lists of data rows
                              {category_name: [row_dict, ...]}
        """
        try:
            logger.info(f"Exporting data to {self.output_file}")
            
            # Create Excel writer
            with pd.ExcelWriter(self.output_file, engine='openpyxl') as writer:
                
                for category_name, data_rows in data_by_category.items():
                    if not data_rows:
                        logger.warning(f"No data for category: {category_name}")
                        continue
                    
                    # Create DataFrame
                    df = pd.DataFrame(data_rows, columns=self.required_columns)
                    
                    # Sanitize sheet name (Excel has 31 char limit and special char restrictions)
                    sheet_name = self._sanitize_sheet_name(category_name)
                    
                    # Write to sheet
                    df.to_excel(writer, sheet_name=sheet_name, index=False)
                    logger.info(f"Written {len(df)} rows to sheet '{sheet_name}'")
            
            # Format the Excel file
            self._format_excel()
            
            logger.info(f"Successfully exported to {self.output_file}")
            logger.info(f"Total sheets: {len(data_by_category)}")
            
            # Print summary
            for category, data in data_by_category.items():
                logger.info(f"  - {category}: {len(data)} records")
                
        except Exception as e:
            logger.error(f"Error exporting to Excel: {e}")
            raise
    
    def _sanitize_sheet_name(self, name: str) -> str:
        """
        Sanitize sheet name to meet Excel requirements
        - Max 31 characters
        - No special characters: : \\ / ? * [ ]
        """
        # Replace invalid characters
        invalid_chars = [':', '\\', '/', '?', '*', '[', ']']
        sanitized = name
        for char in invalid_chars:
            sanitized = sanitized.replace(char, '_')
        
        # Truncate to 31 characters
        if len(sanitized) > 31:
            sanitized = sanitized[:31]
        
        return sanitized
    
    def _format_excel(self):
        """Apply formatting to the Excel file"""
        try:
            wb = load_workbook(self.output_file)
            
            for sheet_name in wb.sheetnames:
                ws = wb[sheet_name]
                
                # Header formatting
                header_fill = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
                header_font = Font(bold=True, color="FFFFFF", size=11)
                
                # Format header row
                for cell in ws[1]:
                    cell.fill = header_fill
                    cell.font = header_font
                    cell.alignment = Alignment(horizontal='center', vertical='center')
                
                # Auto-adjust column widths
                for column in ws.columns:
                    max_length = 0
                    column_letter = get_column_letter(column[0].column)
                    
                    for cell in column:
                        try:
                            if cell.value:
                                cell_length = len(str(cell.value))
                                if cell_length > max_length:
                                    max_length = cell_length
                        except:
                            pass
                    
                    # Set width with limits
                    adjusted_width = min(max_length + 2, 100)
                    if column_letter == 'H':  # Content column
                        adjusted_width = 80
                    elif column_letter in ['A', 'B']:  # Version, Category
                        adjusted_width = 15
                    elif column_letter in ['C', 'D', 'E', 'F']:  # Levels and Title
                        adjusted_width = min(adjusted_width, 40)
                    elif column_letter == 'G':  # URL
                        adjusted_width = 60
                    elif column_letter == 'I':  # Images
                        adjusted_width = 50
                    
                    ws.column_dimensions[column_letter].width = adjusted_width
                
                # Freeze first row
                ws.freeze_panes = 'A2'
                
                logger.info(f"Formatted sheet: {sheet_name}")
            
            wb.save(self.output_file)
            
        except Exception as e:
            logger.error(f"Error formatting Excel: {e}")
            # Don't raise - formatting is optional
