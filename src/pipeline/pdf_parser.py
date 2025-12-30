"""
PDF解析模块 - 精简版
负责读取和解析PDF文件，提取文本和表格
"""
import os
import fitz  # PyMuPDF
import pdfplumber
import pandas as pd
from typing import List, Dict, Any, Tuple
import logging
from tqdm import tqdm

class PDFParser:
    """PDF文档解析器"""
    
    def __init__(self, config: Dict[str, Any]):
        """
        初始化PDF解析器
        
        Args:
            config: 配置字典
        """
        self.config = config
        self.logger = logging.getLogger(__name__)
        
    def extract_text_from_pdf(self, pdf_path: str) -> Dict[int, str]:
        """
        从PDF提取文本内容
        
        Args:
            pdf_path: PDF文件路径
            
        Returns:
            页面编号到文本的映射
        """
        text_content = {}
        
        try:
            with fitz.open(pdf_path) as doc:
                self.logger.info(f"正在提取文本: {pdf_path}")
                
                for page_num in tqdm(range(len(doc)), desc="提取页面文本"):
                    page = doc[page_num]
                    text = page.get_text()
                    
                    # 清理文本
                    text = self._clean_text(text)
                    text_content[page_num + 1] = text
                    
        except Exception as e:
            self.logger.error(f"提取文本时出错: {e}")
            
        return text_content
    
    def extract_tables_from_pdf(self, pdf_path: str) -> Dict[int, List[pd.DataFrame]]:
        """
        从PDF提取表格
        
        Args:
            pdf_path: PDF文件路径
            
        Returns:
            页面编号到表格列表的映射
        """
        tables_by_page = {}
        
        try:
            with pdfplumber.open(pdf_path) as pdf:
                self.logger.info(f"正在提取表格: {pdf_path}")
                
                for page_num, page in enumerate(pdf.pages, 1):
                    tables = page.extract_tables()
                    df_tables = []
                    
                    for table in tables:
                        if table and len(table) > 1:  # 至少包含表头和一行数据
                            try:
                                df = pd.DataFrame(table[1:], columns=table[0] if table[0] else None)
                                df = self._clean_table(df)
                                df_tables.append(df)
                            except Exception as e:
                                self.logger.warning(f"处理表格时出错: {e}")
                    
                    if df_tables:
                        tables_by_page[page_num] = df_tables
                        
        except Exception as e:
            self.logger.error(f"提取表格时出错: {e}")
            
        return tables_by_page
    
    def parse_pdf(self, pdf_path: str) -> Dict[str, Any]:
        """
        解析PDF文件，提取文本和表格
        
        Args:
            pdf_path: PDF文件路径
            
        Returns:
            包含文本和表格的字典
        """
        result = {
            'file_path': pdf_path,
            'file_name': os.path.basename(pdf_path),
            'text': {},
            'tables': {}
        }
        
        # 提取文本
        if self.config.get('text_extraction', True):
            result['text'] = self.extract_text_from_pdf(pdf_path)
        
        # 提取表格
        if self.config.get('table_extraction', True):
            result['tables'] = self.extract_tables_from_pdf(pdf_path)
        
        # 统计信息
        total_pages = len(result['text'])
        total_tables = sum(len(tables) for tables in result['tables'].values())
        
        result['metadata'] = {
            'total_pages': total_pages,
            'total_tables': total_tables,
            'total_text_chars': sum(len(text) for text in result['text'].values())
        }
        
        return result
    
    def _clean_text(self, text: str) -> str:
        """清理文本"""
        # 移除多余空白字符
        lines = text.split('\n')
        cleaned_lines = []
        
        for line in lines:
            line = line.strip()
            if line:  # 跳过空行
                # 合并被分割的单词
                cleaned_lines.append(line)
        
        return '\n'.join(cleaned_lines)
    
    def _clean_table(self, df: pd.DataFrame) -> pd.DataFrame:
        """清理表格数据"""
        # 移除全为NaN的行和列
        df = df.dropna(how='all').reset_index(drop=True)
        
        # 确保列名是字符串
        df.columns = df.columns.astype(str)
        
        # 清理单元格内容
        for col in df.columns:
            # 确保列名是字符串再检查
            if isinstance(col, str):
                if 'Unnamed' in col:
                    # 重命名未命名列
                    df = df.rename(columns={col: f'col_{i}' for i, col in enumerate(df.columns) if 'Unnamed' in col})
        
        return df