#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
百度搜索数据抓取工具 - Dify版本
功能：接收关键词参数，执行百度搜索并返回解析结果
"""

import requests
import json
import re
from urllib.parse import quote
from html.parser import HTMLParser

def main(arg1: str):
    """
    Dify执行入口函数
    :param arg1: 搜索关键词（字符串，多个关键词可用逗号分隔）
    :return: 包含搜索结果的字典
    """
    try:
        # 处理输入参数，支持多关键词
        keywords = [k.strip() for k in arg1.split(',')] if arg1 else ['成都']
        
        # 初始化结果存储
        all_results = []
        
        # 定义百度搜索和解析函数
        def search_and_parse(keyword):
            """执行搜索并解析结果"""
            # 设置请求头
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
                'Accept-Language': 'zh-CN,zh;q=0.8,zh-TW;q=0.7,zh-HK;q=0.5,en-US;q=0.3,en;q=0.2',
                'Connection': 'keep-alive',
                'Referer': 'https://www.baidu.com/',
                'Cookie': 'BAIDUID=B490B5EBF6F3CD402E515D22BCDA1598:FG=1; BDORZ=B490B5EBF6F3CD402E515D22BCDA1598'
            }
            
            # 构建搜索URL
            encoded_keyword = quote(keyword)
            url = f'https://www.baidu.com/s?wd={encoded_keyword}'
            
            # 发送请求
            response = requests.get(url, headers=headers, timeout=10)
            response.raise_for_status()
            
            # 使用标准库HTMLParser解析
            class BaiduParser(HTMLParser):
                def __init__(self):
                    super().__init__()
                    self.in_result = False
                    self.in_title = False
                    self.in_abstract = False
                    self.current_tag = ''
                    self.current_attrs = {}
                    self.results_data = []
                    self.current_result = {}
                    self.title_text = ''
                    self.abstract_text = ''
                    self.url = ''
                    self.tag_stack = []
                    self.class_stack = []
                    self.id_stack = []
                    self.div_count = 0
                    self.result_div_count = 0
                
                def handle_starttag(self, tag, attrs):
                    self.tag_stack.append(tag)
                    attrs_dict = dict(attrs)
                    self.current_attrs = attrs_dict
                    
                    # 提取class和id
                    if 'class' in attrs_dict:
                        self.class_stack.append(attrs_dict['class'])
                    else:
                        self.class_stack.append('')
                    
                    if 'id' in attrs_dict:
                        self.id_stack.append(attrs_dict['id'])
                    else:
                        self.id_stack.append('')
                    
                    # 检测结果容器
                    if tag == 'div':
                        self.div_count += 1
                        # 检测标准结果容器
                        if 'class' in attrs_dict:
                            class_str = attrs_dict['class']
                            if 'result' in class_str and ('c-container' in class_str or self.result_div_count < 20):
                                self.in_result = True
                                self.result_div_count += 1
                                self.current_result = {}
                                self.title_text = ''
                                self.abstract_text = ''
                                self.url = ''
                    
                    # 检测标题
                    elif tag == 'h3' and self.in_result:
                        if 'class' in attrs_dict and 't' in attrs_dict['class']:
                            self.in_title = True
                    
                    # 检测链接
                    elif tag == 'a' and self.in_result:
                        if 'href' in attrs_dict:
                            href = attrs_dict['href']
                            if href.startswith('http') or href.startswith('/'):
                                self.url = href
                    
                    # 检测摘要
                    elif self.in_result and tag in ['div', 'p', 'span']:
                        if 'class' in attrs_dict:
                            class_str = attrs_dict['class']
                            if any(cls in class_str for cls in ['c-abstract', 'content', 'abstract', 'c-span18']):
                                self.in_abstract = True
                
                def handle_endtag(self, tag):
                    self.tag_stack.pop()
                    self.class_stack.pop()
                    self.id_stack.pop()
                    
                    if tag == 'div' and self.in_result and self.result_div_count > 0:
                        # 保存当前结果
                        if self.title_text.strip() and (self.url or self.abstract_text.strip()):
                            self.current_result = {
                                'title': self.title_text.strip(),
                                'url': self.url.strip(),
                                'abstract': self.abstract_text.strip()
                            }
                            self.results_data.append(self.current_result)
                            # 限制结果数量
                            if len(self.results_data) >= 15:
                                pass
                        self.in_result = False
                    
                    elif tag == 'h3':
                        self.in_title = False
                    
                    elif tag in ['div', 'p', 'span']:
                        self.in_abstract = False
                
                def handle_data(self, data):
                    if self.in_title:
                        self.title_text += data
                    elif self.in_abstract:
                        self.abstract_text += data
                    elif self.in_result and self.tag_stack and self.tag_stack[-1] in ['p', 'span']:
                        # 尝试获取其他文本作为摘要
                        if len(self.abstract_text) < 200 and len(data.strip()) > 15:
                            self.abstract_text += ' ' + data
            
            # 创建解析器实例并解析
            parser = BaiduParser()
            parser.feed(response.text)
            results = []
            
            # 函数：验证结果是否有效
            def is_valid_result(title, url, summary):
                if not title or len(title) < 2:
                    return False
                if not url or (url.startswith('/') and len(url) < 5):
                    return False
                invalid_patterns = ['javascript:', 'about:blank', '#']
                if any(pattern in url for pattern in invalid_patterns):
                    return False
                return True
            
            # 函数：检查重复
            def is_duplicate(results, url):
                for result in results:
                    if url in result['URL'] or result['URL'] in url:
                        return True
                return False
            
            # 函数：清洗摘要
            def clean_summary(summary, title):
                if not summary:
                    return ""
                
                # 去除JSON格式垃圾信息
                if summary.startswith('s-data:{'):
                    try:
                        text_matches = re.findall(r'"text":"(.*?)"', summary)
                        if text_matches:
                            summary = ' '.join(text_matches)
                        else:
                            start_idx = summary.find('"text":"')
                            if start_idx > 0:
                                summary = summary[start_idx+8:]
                                end_idx = summary.find('"')
                                if end_idx > 0:
                                    summary = summary[:end_idx]
                    except Exception:
                        pass
                
                # 去除HTML标签
                summary = re.sub(r'<[^>]+>', '', summary)
                
                # 去除多余的空白字符
                summary = re.sub(r'\s+', ' ', summary).strip()
                
                # 如果摘要几乎就是标题，返回空
                if title and summary and (summary == title or len(summary) < len(title) * 1.5):
                    if summary.lower().startswith(title.lower()[:10]) and len(summary) < len(title) + 20:
                        return ""
                
                # 限制摘要长度
                if len(summary) > 300:
                    summary = summary[:300] + '...'
                
                return summary
            
            # 从解析器获取结果并处理
            parser_results = parser.results_data
            
            # 基于正则表达式的辅助提取函数
            def extract_from_html(pattern, html_content):
                matches = re.findall(pattern, html_content, re.DOTALL | re.MULTILINE)
                return matches
            
            # 补充提取更多结果（使用正则表达式）
            # 提取标准搜索结果
            standard_pattern = r'<div class="result c-container"[^>]*>(.*?)</div>'
            standard_matches = extract_from_html(standard_pattern, response.text)
            
            # 提取其他类型结果
            other_pattern = r'<div class="result-op"[^>]*>(.*?)</div>'
            other_matches = extract_from_html(other_pattern, response.text)
            
            # 合并所有潜在结果
            all_html_segments = parser_results + standard_matches + other_matches
            
            # 处理每个结果
            processed_urls = set()
            
            for i, item in enumerate(all_html_segments):
                try:
                    title = ""
                    url = ""
                    summary = ""
                    cover_url = ""
                    
                    # 如果是解析器结果
                    if isinstance(item, dict):
                        title = item.get('title', '')
                        url = item.get('url', '')
                        summary = item.get('abstract', '')
                    # 如果是HTML片段
                    elif isinstance(item, str):
                        # 提取标题
                        title_match = re.search(r'<h3[^>]*>.*?<a[^>]*>(.*?)</a>.*?</h3>', item, re.DOTALL)
                        if title_match:
                            title = re.sub(r'<[^>]+>', '', title_match.group(1)).strip()
                        
                        # 提取URL
                        url_match = re.search(r'<a[^>]*href=["\'](.*?)["\']', item)
                        if url_match:
                            url = url_match.group(1)
                        
                        # 提取摘要
                        abstract_matches = re.findall(r'<div class=["\'](?:c-abstract|content|abstract)["\'][^>]*>(.*?)</div>', item, re.DOTALL)
                        if abstract_matches:
                            summary = re.sub(r'<[^>]+>', '', abstract_matches[0]).strip()
                        
                        # 尝试提取p标签内容
                        if not summary:
                            p_matches = re.findall(r'<p[^>]*>(.*?)</p>', item, re.DOTALL)
                            for p_match in p_matches:
                                p_text = re.sub(r'<[^>]+>', '', p_match).strip()
                                if len(p_text) > 15:
                                    summary = p_text[:200]
                                    break
                    
                    # 使用正则提取更多潜在信息
                    if not title:
                        title_match = re.search(r'<title[^>]*>(.*?)</title>', response.text)
                        if title_match:
                            title = title_match.group(1).strip()
                    
                    # 清洗摘要
                    summary = clean_summary(summary, title)
                    
                    # 处理相对URL
                    if url.startswith('/'):
                        url = 'https://www.baidu.com' + url
                    
                    # 提取封面URL
                    img_match = re.search(r'<img[^>]*src=["\'](.*?)["\']', item if isinstance(item, str) else str(parser_results), re.DOTALL)
                    if img_match:
                        cover_url = img_match.group(1)
                    
                    # 验证结果并去重
                    if is_valid_result(title, url, summary):
                        # 使用URL的哈希作为去重标识
                        url_hash = hash(url)
                        if url_hash not in processed_urls:
                            processed_urls.add(url_hash)
                            results.append({
                                '关键词': keyword,
                                '标题': title,
                                '摘要': summary,
                                'URL': url,
                                '封面URL': cover_url
                            })
                            
                            # 限制结果数量
                            if len(results) >= 15:
                                break
                except Exception:
                    continue
            
            # 确保有足够的结果，如果不够，使用更通用的正则提取
            if len(results) < 5:
                # 使用更通用的模式提取所有可能的链接和文本
                general_pattern = r'<a[^>]*href=["\'](http[^"]*)["\'][^>]*>(.*?)</a>'
                general_matches = extract_from_html(general_pattern, response.text)
                
                for url, title_html in general_matches[:20]:  # 限制检查数量
                    try:
                        # 清理标题
                        title = re.sub(r'<[^>]+>', '', title_html).strip()
                        
                        # 跳过广告和不相关链接
                        if not title or len(title) < 5 or '广告' in title or 'javascript' in url:
                            continue
                        
                        # 尝试提取摘要
                        # 找到链接附近的文本作为摘要
                        url_pos = response.text.find(url)
                        if url_pos > -1:
                            # 提取URL周围的文本
                            context_start = max(0, url_pos - 500)
                            context_end = min(len(response.text), url_pos + 500)
                            context = response.text[context_start:context_end]
                            
                            # 移除HTML标签
                            clean_context = re.sub(r'<[^>]+>', '', context)
                            # 提取可能的摘要
                            words = clean_context.split()
                            # 寻找包含关键词的句子
                            keyword_positions = []
                            for i, word in enumerate(words):
                                if keyword in word:
                                    keyword_positions.append(i)
                            
                            if keyword_positions:
                                # 提取包含关键词的句子
                                pos = keyword_positions[0]
                                start = max(0, pos - 10)
                                end = min(len(words), pos + 10)
                                summary = ' '.join(words[start:end])[:200]
                            else:
                                # 提取前几个有意义的句子
                                meaningful_words = [w for w in words if len(w) > 2][:20]
                                summary = ' '.join(meaningful_words)[:200]
                        
                        # 清洗摘要
                        summary = clean_summary(summary, title)
                        
                        # 验证结果并去重
                        if is_valid_result(title, url, summary):
                            url_hash = hash(url)
                            if url_hash not in processed_urls:
                                processed_urls.add(url_hash)
                                results.append({
                                    '关键词': keyword,
                                    '标题': title,
                                    '摘要': summary,
                                    'URL': url,
                                    '封面URL': ''
                                })
                                
                                if len(results) >= 15:
                                    break
                    except Exception:
                        continue
            
            return results[:15]  # 限制结果数量
        
        # 处理每个关键词
        for keyword in keywords:
            if keyword:
                results = search_and_parse(keyword)
                all_results.extend(results)
        
        # 返回结果（转换为JSON字符串）
        result_dict = {
            "result": {
                "total_results": len(all_results),
                "search_keywords": keywords,
                "results": all_results
            }
        }
        return json.dumps(result_dict, ensure_ascii=False)
        
    except Exception as e:
        error_dict = {
            "result": {
                "error": f"执行过程中出错: {str(e)}",
                "status": "failed"
            }
        }
        return json.dumps(error_dict, ensure_ascii=False)

# 如果需要单独测试
if __name__ == "__main__":
    # 测试示例
    test_result = main("成都")
    print(json.dumps(test_result, ensure_ascii=False, indent=2))