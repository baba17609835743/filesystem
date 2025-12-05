#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
雅安市人民政府网站搜索数据抓取工具
功能：接收关键词参数，执行雅安政府网站搜索并返回解析结果
"""

import requests
import json
import re
from urllib.parse import quote
from html.parser import HTMLParser
import time
import random

def main(arg1: str):
    """
    执行入口函数
    :param arg1: 搜索关键词（字符串，多个关键词可用逗号分隔）
    :return: 包含搜索结果的JSON字符串
    """
    try:
        # 处理输入参数，支持多关键词
        keywords = [k.strip() for k in arg1.split(',')] if arg1 else ['川超']
        
        # 初始化结果存储
        all_results = []
        
        # 定义雅安政府网站搜索和解析函数
        def search_and_parse(keyword):
            """执行搜索并解析结果"""
            # 设置请求头，使用用户提供的请求头信息
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36 Edg/142.0.0.0',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7',
                'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8,en-GB;q=0.7,en-US;q=0.6',
                'Connection': 'keep-alive',
                'Referer': f'https://www.yaan.gov.cn/search.html?q={quote("川超")}',
                'Upgrade-Insecure-Requests': '1',
                'Cache-Control': 'max-age=0',
                'Sec-Fetch-Dest': 'document',
                'Sec-Fetch-Mode': 'navigate',
                'Sec-Fetch-Site': 'same-origin',
                'Sec-Fetch-User': '?1',
                'Accept-Encoding': 'gzip, deflate, br, zstd'
            }
            
            # 添加Cookie以模拟真实用户
            headers['Cookie'] = 'JSESSIONID=14E9D5279E040F95CF9026AB5DDAD21C; CT6TS=tlgHBIBZ-tNGHego2SLg6dXlDA9hMyb6P7CarOJBIL0; CT6T=3c92b1'
            
            # 构建搜索URL
            encoded_keyword = quote(keyword)
            url = f'https://www.yaan.gov.cn/search.html?q={encoded_keyword}'
            
            # 添加随机延迟以避免被反爬
            time.sleep(random.uniform(1, 3))
            
            # 发送请求
            try:
                response = requests.get(url, headers=headers, timeout=15)
                response.raise_for_status()
                response.encoding = response.apparent_encoding
            except Exception as e:
                print(f"请求出错: {str(e)}")
                return []
            
            # 使用标准库HTMLParser解析
            class YaanParser(HTMLParser):
                def __init__(self):
                    super().__init__()
                    self.in_result = False
                    self.in_title = False
                    self.in_abstract = False
                    self.in_date = False
                    self.in_source = False
                    self.current_tag = ''
                    self.current_attrs = {}
                    self.results_data = []
                    self.current_result = {}
                    self.title_text = ''
                    self.abstract_text = ''
                    self.url = ''
                    self.date = ''
                    self.source = ''
                    self.tag_stack = []
                    self.class_stack = []
                    self.id_stack = []
                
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
                    
                    # 根据雅安市人民政府网站的HTML结构检测结果容器
                    # 根据web参考结果，可能的结果容器样式
                    if tag == 'div':
                        if 'class' in attrs_dict:
                            class_str = attrs_dict['class']
                            # 检测结果项容器
                            if 'search-result-item' in class_str or 'result-item' in class_str:
                                self.in_result = True
                                self.current_result = {}
                                self.title_text = ''
                                self.abstract_text = ''
                                self.url = ''
                                self.date = ''
                                self.source = ''
                    
                    # 检测标题区域
                    elif (tag == 'h3' or tag == 'h4' or tag == 'h5') and self.in_result:
                        self.in_title = True
                    
                    # 检测链接
                    elif tag == 'a' and self.in_result:
                        if 'href' in attrs_dict:
                            href = attrs_dict['href']
                            # 保存URL
                            self.url = href
                            # 对于包含标题的链接，设置in_title为True
                            if tag in ['h3', 'h4', 'h5'] or ('class' in attrs_dict and 'title' in attrs_dict['class']):
                                self.in_title = True
                    
                    # 检测摘要区域
                    elif self.in_result and tag in ['div', 'p', 'span']:
                        if 'class' in attrs_dict:
                            class_str = attrs_dict['class']
                            if any(cls in class_str for cls in ['abstract', 'content', 'summary', 'desc']):
                                self.in_abstract = True
                    
                    # 检测日期区域
                    elif self.in_result and tag in ['span', 'div']:
                        if 'class' in attrs_dict:
                            class_str = attrs_dict['class']
                            if any(cls in class_str for cls in ['date', 'time', 'datetime', '发布时间']):
                                self.in_date = True
                    
                    # 检测来源区域
                    elif self.in_result and tag in ['span', 'div']:
                        if 'class' in attrs_dict:
                            class_str = attrs_dict['class']
                            if any(cls in class_str for cls in ['source', '来源', 'author', '单位']):
                                self.in_source = True
                
                def handle_endtag(self, tag):
                    self.tag_stack.pop()
                    self.class_stack.pop()
                    self.id_stack.pop()
                    
                    if tag == 'div' and self.in_result:
                        # 保存当前结果
                        if self.title_text.strip() and (self.url or self.abstract_text.strip()):
                            self.current_result = {
                                'title': self.title_text.strip(),
                                'url': self.url.strip(),
                                'abstract': self.abstract_text.strip(),
                                'date': self.date.strip(),
                                'source': self.source.strip()
                            }
                            self.results_data.append(self.current_result)
                        self.in_result = False
                    
                    elif tag in ['h3', 'h4', 'h5', 'a']:
                        self.in_title = False
                    
                    elif tag in ['div', 'p', 'span']:
                        self.in_abstract = False
                        self.in_date = False
                        self.in_source = False
                
                def handle_data(self, data):
                    # 过滤掉JavaScript代码和空白文本
                    if data.strip() and not any(pattern in data for pattern in ['script', 'function', 'var ', 'let ', 'const ', '=', '&&', '||', '()', '{}', '[]', ';']):
                        if self.in_title:
                            self.title_text += data
                        elif self.in_abstract:
                            self.abstract_text += data
                        elif self.in_date:
                            self.date += data
                        elif self.in_source:
                            self.source += data
            
            # 创建解析器实例并解析
            parser = YaanParser()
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
            
            # 函数：清洗摘要
            def clean_summary(summary, title):
                if not summary:
                    return ""
                
                # 1. 移除任何JSON格式的内容，包括字段名和值
                # 匹配完整的JSON对象格式
                summary = re.sub(r'\{[^\}]*\}', '', summary)
                # 匹配JSON数组格式
                summary = re.sub(r'\[[^\]]*\]', '', summary)
                # 使用更简单安全的方式移除字段名格式，避免复杂正则导致的语法错误
                # 先移除常见的JSON字段格式
                common_field_patterns = [
                    r'"标题":[^,\n]*', r"'标题':[^,\n]*",
                    r'"摘要":[^,\n]*', r"'摘要':[^,\n]*",
                    r'"URL":[^,\n]*', r"'URL':[^,\n]*",
                    r'"发布时间":[^,\n]*', r"'发布时间':[^,\n]*",
                    r'"来源":[^,\n]*', r"'来源':[^,\n]*",
                    r'"关键词":[^,\n]*', r"'关键词':[^,\n]*"
                ]
                for pattern in common_field_patterns:
                    summary = re.sub(pattern, '', summary)
                
                # 2. 去除HTML标签
                summary = re.sub(r'<[^>]+>', '', summary)
                
                # 3. 去除多余的引号和特殊字符
                summary = re.sub(r'[\"\'<>\[\]\{\}\(\)]', '', summary)
                
                # 4. 去除JavaScript相关内容
                summary = re.sub(r'javascript:.*?(?=\s|$)', '', summary, flags=re.IGNORECASE)
                
                # 5. 去除URL
                summary = re.sub(r'https?://\S+', '', summary)
                
                # 6. 去除多余的空白字符
                summary = re.sub(r'\s+', ' ', summary).strip()
                
                # 7. 移除字段名标识的普通文本形式
                field_names = ['标题', '摘要', 'URL', '发布时间', '来源', '关键词']
                for field in field_names:
                    # 匹配字段名后跟冒号或空格的情况
                    summary = re.sub(r'\b' + re.escape(field) + r'[:：]?\s*', '', summary)
                
                # 8. 过滤掉不相关的内容
                unwanted_patterns = ['链接导航', '中国政府网', '四川省政府网站', '市（州）政府网站', '上一页', '下一页', '首页', '尾页']
                for pattern in unwanted_patterns:
                    summary = summary.replace(pattern, '')
                
                # 9. 移除日期格式的文本
                summary = re.sub(r'\d{4}[-/]\d{1,2}[-/]\d{1,2}', '', summary)
                
                # 10. 分割并重新构建摘要，去除重复内容
                words = summary.split()
                # 使用集合去重，但保持一定顺序
                seen = set()
                unique_words = []
                for word in words:
                    if word not in seen:
                        seen.add(word)
                        unique_words.append(word)
                summary = ' '.join(unique_words)
                
                # 11. 如果摘要几乎就是标题，返回空
                if title and summary:
                    if summary == title or (len(summary) < len(title) * 1.5 and summary.startswith(title[:10])):
                        return ""
                
                # 12. 限制摘要长度
                if len(summary) > 150:
                    summary = summary[:150] + '...'
                
                # 13. 如果摘要太短或没有实际内容，返回空
                if len(summary) < 15 or not re.search(r'[\u4e00-\u9fa5]{8,}', summary):
                    return ""
                
                return summary
            
            # 从解析器获取结果并处理
            parser_results = parser.results_data
            
            # 基于正则表达式的辅助提取函数
            def extract_from_html(pattern, html_content):
                matches = re.findall(pattern, html_content, re.DOTALL | re.MULTILINE)
                return matches
            
            # 补充提取更多结果（使用正则表达式）
            # 基于web参考中的HTML结构，创建正则表达式模式
            # 检测可能的结果项
            result_pattern = r'<div[^>]*class=["\'].*?(search-result|result-item).*?["\'][^>]*>(.*?)</div>'
            result_matches = extract_from_html(result_pattern, response.text)
            
            # 合并所有潜在结果
            # 将正则结果转换为字典格式
            regex_results = []
            for match in result_matches:
                html_content = match[1] if len(match) > 1 else match[0]
                try:
                    # 提取标题
                    title_match = re.search(r'<h[3-6][^>]*>.*?<a[^>]*>(.*?)</a>.*?</h[3-6]>', html_content, re.DOTALL) or \
                                re.search(r'<a[^>]*class=["\'].*?title.*?["\'][^>]*>(.*?)</a>', html_content, re.DOTALL)
                    title = re.sub(r'<[^>]+>', '', title_match.group(1)).strip() if title_match else ''
                    
                    # 提取URL
                    url_match = re.search(r'<a[^>]*href=["\'](.*?)["\']', html_content)
                    url = url_match.group(1).strip() if url_match else ''
                    
                    # 提取摘要
                    abstract_match = re.search(r'<div[^>]*class=["\'].*?(abstract|content|summary).*?["\'][^>]*>(.*?)</div>', html_content, re.DOTALL) or \
                                    re.search(r'<p[^>]*>(.*?)</p>', html_content, re.DOTALL)
                    summary = re.sub(r'<[^>]+>', '', abstract_match.group(1)).strip() if abstract_match else ''
                    
                    # 提取日期
                    date_match = re.search(r'<span[^>]*class=["\'].*?(date|time).*?["\'][^>]*>(.*?)</span>', html_content) or \
                                re.search(r'(\d{4}-\d{1,2}-\d{1,2})', html_content)
                    date = re.sub(r'<[^>]+>', '', date_match.group(2)).strip() if date_match and len(date_match.groups()) > 1 else (date_match.group(1) if date_match else '')
                    
                    # 提取来源
                    source_match = re.search(r'<span[^>]*class=["\'].*?(source|来源).*?["\'][^>]*>(.*?)</span>', html_content) or \
                                  re.search(r'来源[：:](.*?)[<\n]', html_content)
                    source = re.sub(r'<[^>]+>', '', source_match.group(2)).strip() if source_match and len(source_match.groups()) > 1 else (source_match.group(1) if source_match else '')
                    
                    regex_results.append({
                        'title': title,
                        'url': url,
                        'abstract': summary,
                        'date': date,
                        'source': source
                    })
                except Exception:
                    continue
            
            # 合并解析器结果和正则结果，确保不重复
            all_results_list = []
            seen_urls = set()
            
            # 先添加解析器结果
            for item in parser_results:
                url = item.get('url', '')
                if url not in seen_urls:
                    seen_urls.add(url)
                    all_results_list.append(item)
            
            # 再添加正则结果，如果URL尚未存在
            for item in regex_results:
                url = item.get('url', '')
                if url not in seen_urls:
                    seen_urls.add(url)
                    all_results_list.append(item)
            
            # 处理每个结果
            processed_urls = set()
            
            for item in all_results_list:
                try:
                    title = item.get('title', '').strip()
                    url = item.get('url', '').strip()
                    summary = item.get('abstract', '').strip()
                    date = item.get('date', '').strip()
                    source = item.get('source', '').strip() or '雅安市人民政府网站'
                    
                    # 清洗摘要
                    summary = clean_summary(summary, title)
                    
                    # 处理相对URL
                    if url.startswith('/'):
                        url = 'https://www.yaan.gov.cn' + url
                    elif not url.startswith('http'):
                        url = 'https://www.yaan.gov.cn/' + url
                    
                    # 验证结果并去重
                    if is_valid_result(title, url, summary) and len(title) > 5:
                        # 过滤掉不相关的政府网站
                        if 'gov.cn' in url and 'yaan.gov.cn' not in url:
                            continue
                        
                        # 确保URL是雅安市人民政府网站的
                        if 'yaan.gov.cn' not in url:
                            continue
                        
                        # 使用URL的哈希作为去重标识
                        url_hash = hash(url)
                        if url_hash not in processed_urls:
                            processed_urls.add(url_hash)
                            
                            # 构建结果项（确保每个字段只添加一次）
                            if not summary:
                                # 如果摘要为空，使用简短说明
                                summary = "摘要内容不可用"
                            
                            # 使用严格格式确保JSON正确构建
                            result_item = {}
                            result_item['关键词'] = keyword
                            result_item['标题'] = title
                            result_item['摘要'] = summary
                            result_item['URL'] = url
                            result_item['发布时间'] = date if date else "未知"
                            result_item['来源'] = source
                            
                            # 仅添加未包含的结果（基于URL）
                            if not any(item['URL'] == result_item['URL'] for item in results):
                                results.append(result_item)
                            
                            # 限制结果数量
                            if len(results) >= 20:
                                break
                except Exception:
                    continue
            
            # 确保有足够的结果，如果不够，使用更通用的正则提取
            if len(results) < 5:
                # 使用更通用的模式提取所有可能的链接和文本
                general_pattern = r'<a[^>]*href=["\'](http[^\"]*)["\'][^>]*>(.*?)</a>'
                general_matches = extract_from_html(general_pattern, response.text)
                
                for url, title_html in general_matches[:30]:  # 检查更多结果
                    try:
                        # 清理标题
                        title = re.sub(r'<[^>]+>', '', title_html).strip()
                        
                        # 跳过广告和不相关链接
                        if not title or len(title) < 5 or 'javascript' in url:
                            continue
                        
                        # 尝试提取摘要
                        url_pos = response.text.find(url)
                        if url_pos > -1:
                            # 提取URL周围的文本
                            context_start = max(0, url_pos - 800)
                            context_end = min(len(response.text), url_pos + 800)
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
                                start = max(0, pos - 15)
                                end = min(len(words), pos + 15)
                                summary = ' '.join(words[start:end])[:300]
                            else:
                                # 提取前几个有意义的句子
                                meaningful_words = [w for w in words if len(w) > 2][:25]
                                summary = ' '.join(meaningful_words)[:300]
                        
                        # 尝试提取日期
                        date = ''
                        date_match = re.search(r'(\d{4}-\d{1,2}-\d{1,2})', clean_context if 'clean_context' in locals() else '')
                        if date_match:
                            date = date_match.group(1)
                        
                        # 清洗摘要
                        summary = clean_summary(summary, title)
                        
                        # 验证结果并去重
                        if is_valid_result(title, url, summary):
                            url_hash = hash(url)
                            if url_hash not in processed_urls:
                                processed_urls.add(url_hash)
                                
                                # 使用严格格式确保JSON正确构建，避免字段重复
                                result_item = {}
                                result_item['关键词'] = keyword
                                result_item['标题'] = title
                                result_item['摘要'] = summary if summary else "摘要内容不可用"
                                result_item['URL'] = url
                                result_item['发布时间'] = date if date else "未知"
                                result_item['来源'] = '雅安市人民政府网站'
                                
                                # 仅添加未包含的结果（基于URL）
                                if not any(item['URL'] == result_item['URL'] for item in results):
                                    results.append(result_item)
                                
                                if len(results) >= 20:
                                    break
                    except Exception:
                        continue
            
            # 对结果按日期排序（如果有日期的话）
            def sort_by_date(result):
                date_str = result.get('发布时间', '')
                if date_str:
                    try:
                        # 尝试将日期字符串转换为可比较的形式
                        parts = re.findall(r'\d+', date_str)
                        if len(parts) >= 3:
                            return (int(parts[0]), int(parts[1]), int(parts[2]))
                    except:
                        pass
                # 没有日期的结果放在最后
                return (0, 0, 0)
            
            results.sort(key=sort_by_date, reverse=True)
            
            return results[:20]  # 限制结果数量
        
        # 处理每个关键词
        for keyword in keywords:
            if keyword:
                results = search_and_parse(keyword)
                all_results.extend(results)
        
        # 过滤最终结果，只保留有价值的条目
        filtered_results = []
        seen_titles = set()
        
        for result in all_results:
            # 去除重复标题
            title_lower = result['标题'].lower()
            if title_lower not in seen_titles:
                # 只保留包含关键词或来自雅安政府网站的结果
                if (any(keyword in result['标题'] or keyword in result['摘要'] for keyword in keywords) or 
                    'yaan.gov.cn' in result['URL']):
                    seen_titles.add(title_lower)
                    filtered_results.append(result)
        
        # 返回结果（转换为JSON字符串）
        result_dict = {
            "result": {
                "total_results": len(filtered_results),
                "search_keywords": keywords,
                "results": filtered_results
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
    # 测试示例 - 使用川超作为关键词
    test_result = main("川超")
    try:
        # 解析JSON以美化输出
        parsed_result = json.loads(test_result)
        print(json.dumps(parsed_result, ensure_ascii=False, indent=2))
    except Exception:
        print(test_result)