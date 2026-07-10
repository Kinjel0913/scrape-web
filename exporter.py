"""
Data Exporter Module
Handles exporting scraped data to Excel with formatting
"""

import logging
import pandas as pd
from typing import List, Dict
import os
from datetime import datetime

logger = logging.getLogger(__name__)


class DataExporter:
    """Export scraped data to Excel format"""
    
    def __init__(self, output_filename: str = 'oracle_readiness_export.xlsx'):
        """
        Initialize the exporter
        
        Args:
            output_filename: Name of the output Excel file
        """
        self.output_filename = output_filename
        
    def export_to_excel(self, data: List[Dict], incremental: bool = False) -> bool:
        """
        Export data to Excel file
        
        Args:
            data: List of dictionaries with scraped data
            incremental: If True, append to existing file
            
        Returns:
            bool: True if export successful, False otherwise
        """
        try:
            if not data:
                logger.warning("No data to export")
                return False
            
            logger.info(f"Exporting {len(data)} records to {self.output_filename}")
            
            # Create DataFrame
            df = pd.DataFrame(data)
            
            # Ensure all required columns exist
            required_columns = ['Level1', 'Level2', 'Level3', 'Title', 'URL', 'Content', 'Images']
            for col in required_columns:
                if col not in df.columns:
                    df[col] = ''
            
            # Reorder columns
            df = df[required_columns]
            
            # If incremental and file exists, append
            if incremental and os.path.exists(self.output_filename):
                try:
                    existing_df = pd.read_excel(self.output_filename)
                    df = pd.concat([existing_df, df], ignore_index=True)
                    
                    # Remove duplicates based on URL
                    df = df.drop_duplicates(subset=['URL'], keep='last')
                    logger.info(f"Merged with existing data, total records: {len(df)}")
                except Exception as e:
                    logger.warning(f"Could not merge with existing file: {e}")
            
            # Export to Excel with formatting
            with pd.ExcelWriter(self.output_filename, engine='openpyxl') as writer:
                df.to_excel(writer, index=False, sheet_name='Oracle Readiness')
                
                # Get the worksheet
                worksheet = writer.sheets['Oracle Readiness']
                
                # Auto-adjust column widths
                self._adjust_column_widths(worksheet, df)
                
                # Apply formatting
                self._apply_formatting(worksheet)
            
            logger.info(f"Successfully exported to {self.output_filename}")
            logger.info(f"Total records: {len(df)}")
            
            return True
            
        except Exception as e:
            logger.error(f"Error exporting to Excel: {e}")
            return False
    
    def _adjust_column_widths(self, worksheet, df):
        """
        Auto-adjust column widths based on content
        
        Args:
            worksheet: openpyxl worksheet object
            df: pandas DataFrame
        """
        try:
            for idx, column in enumerate(df.columns, 1):
                # Get maximum length in column
                max_length = max(
                    df[column].astype(str).apply(len).max(),
                    len(str(column))
                )
                
                # Set column width with some padding
                # Limit maximum width to avoid extremely wide columns
                adjusted_width = min(max_length + 2, 100)
                
                # Special handling for Content column
                if column == 'Content':
                    adjusted_width = 80
                elif column == 'URL':
                    adjusted_width = 60
                
                worksheet.column_dimensions[chr(64 + idx)].width = adjusted_width
                
        except Exception as e:
            logger.warning(f"Error adjusting column widths: {e}")
    
    def _apply_formatting(self, worksheet):
        """
        Apply formatting to the worksheet
        
        Args:
            worksheet: openpyxl worksheet object
        """
        try:
            from openpyxl.styles import Font, Alignment, PatternFill
            
            # Format header row
            header_fill = PatternFill(start_color='366092', end_color='366092', fill_type='solid')
            header_font = Font(bold=True, color='FFFFFF')
            
            for cell in worksheet[1]:
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(horizontal='center', vertical='center')
            
            # Format data rows
            for row in worksheet.iter_rows(min_row=2):
                for cell in row:
                    cell.alignment = Alignment(vertical='top', wrap_text=True)
            
            # Freeze the header row
            worksheet.freeze_panes = 'A2'
            
            logger.debug("Applied formatting to worksheet")
            
        except Exception as e:
            logger.warning(f"Error applying formatting: {e}")
    
    def save_checkpoint(self, data: List[Dict], checkpoint_num: int):
        """
        Save incremental checkpoint during scraping
        
        Args:
            data: Current scraped data
            checkpoint_num: Checkpoint number
        """
        try:
            checkpoint_filename = f"checkpoint_{checkpoint_num}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
            
            df = pd.DataFrame(data)
            df.to_excel(checkpoint_filename, index=False)
            
            logger.info(f"Saved checkpoint: {checkpoint_filename}")
            
        except Exception as e:
            logger.error(f"Error saving checkpoint: {e}")
    
    def export_failed_urls(self, failed_urls: List[Dict]):
        """
        Export failed URLs to a separate file for review
        
        Args:
            failed_urls: List of failed URL records
        """
        try:
            if not failed_urls:
                return
            
            filename = 'failed_urls.xlsx'
            df = pd.DataFrame(failed_urls)
            df.to_excel(filename, index=False)
            
            logger.info(f"Exported {len(failed_urls)} failed URLs to {filename}")
            
        except Exception as e:
            logger.error(f"Error exporting failed URLs: {e}")
