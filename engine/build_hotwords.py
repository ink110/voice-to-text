#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从知识库标题/作者/标签里抽取专有名词，生成 hotwords.auto.txt。

手动词表 hotwords.txt 永远优先保留；自动词表只做补充。
"""

import os
import re
import time
from collections import Counter

import jieba.posseg as pseg

APP_DIR = os.path.dirname(os.path.abspath(__file__))
VAULT = os.environ.get("VOICE_TO_TEXT_VAULT", "")
MANUAL = os.path.join(APP_DIR, "hotwords.txt")
OUT = os.path.join(APP_DIR, "hotwords.auto.txt")
MAX_AUTO = 60
MANUAL_SET = set()

STOP = set("""
今天 昨天 明天 现在 最近 之前 以后 我们 你们 他们 大家 自己 别人 这个 那个 这些 那些
可以 已经 因为 所以 如果 但是 然后 就是 不是 还是 一个 一些 什么 怎么 为什么 这样 那样
时候 东西 问题 内容 方法 分享 笔记 文章 视频 公众号 小红书 抖音 微信 知识库 专题 收藏
来源 作者 标题 时间 数据 工具 教程 方法 经验 思考 观点 案例 项目 产品 设计 用户 体验
第一个 第二个 第三个 第一部分 第二部分 最后 首先 其次 另外 同时 其实 当然 可能 应该
小红 比特 红利 索引 正文 加薪 开学典礼 明治维新 大家 东西 新世界 文明 抽奖 赛博
""".split())
META_STOP = set("""
title source tags created description published author platform stats clippings video name id url order album album_id album_order album_url albums biz scene action getalbum appmsgalbum mp mid idx sn chksm
""".split())
LATIN_STOP = set("""
the and for with from this that you your are was were will can not have has had
com cn www http https html markdown md json api sdk app apps ai llm mcp
agent code skill item start end active pro max mini lite plus index data info status type updated to topics skills ink asr coverage build seed
""".split())

LATIN = re.compile(r"[A-Za-z][A-Za-z0-9._+\-]{1,}")
CJK = re.compile(r"[一-鿿]+")
FM = re.compile(r"^---\n(.*?)\n---\n", re.S)


def recent(path, days):
    try:
        return time.time() - os.path.getmtime(path) <= days * 86400
    except OSError:
        return False


def strip_urls(s):
    s = re.sub(r"https?://\S+", " ", s)
    s = re.sub(r"mp\.weixin\.qq\.com\S*", " ", s)
    return s


def collect_texts():
    texts = []  # (weight, text)
    link_re = re.compile(r"\[\[([^\]|#]+)")
    topics = os.path.join(VAULT, "02-topics") if VAULT else ""
    if topics and os.path.isdir(topics):
        for topic in os.listdir(topics):
            tdir = os.path.join(topics, topic)
            index = os.path.join(tdir, "index.md")
            if os.path.exists(index):
                raw = open(index, encoding="utf-8", errors="ignore").read()[:30000]
                for name in link_re.findall(raw):
                    if "/" in name or name.lower().endswith((".jpg", ".png", ".gif", ".webp")):
                        continue
                    texts.append((5, name))
            cdir = os.path.join(tdir, "00-收集")
            if os.path.isdir(cdir):
                for name in os.listdir(cdir):
                    if not name.endswith(".md"):
                        continue
                    p = os.path.join(cdir, name)
                    if not recent(p, 120):
                        continue
                    stem = re.sub(r"^\d+[- ]*", "", name[:-3])
                    texts.append((5, stem))
                    raw = open(p, encoding="utf-8", errors="ignore").read()
                    m = FM.search(raw)
                    if m:
                        fm = m.group(1)
                        for key in ("title", "author", "tags"):
                            for line in fm.splitlines():
                                if line.strip().startswith(key + ":"):
                                    texts.append((5, line.split(":", 1)[1]))
    return texts


def extract(text, weight, counter):
    for w in LATIN.findall(text):
        low = w.lower()
        if low in LATIN_STOP or low in META_STOP or len(low) < 2:
            continue
        if "." in w or "/" in w or len(w) > 24:
            continue
        if w.lower().endswith(("jpg", "png", "gif", "webp", "md", "txt")):
            continue
        if any(w.lower() in m.lower() for m in MANUAL_SET):
            continue
        counter[w] += weight
    for seg in CJK.findall(text):
        for word, flag in pseg.cut(seg):
            word = word.strip()
            if len(word) < 2 or word in STOP or word in META_STOP:
                continue
            if "/" in word or word in MANUAL_SET:
                continue
            if any(m.startswith(word) and len(m) > len(word) for m in MANUAL_SET):
                continue
            if any(word.startswith(m) and len(word) > len(m) for m in MANUAL_SET):
                continue
            if flag in ("nr", "nz", "eng", "nrt") or (flag == "nt" and len(word) >= 3):
                counter[word] += weight


def main():
    manual = []
    if os.path.exists(MANUAL):
        with open(MANUAL, encoding="utf-8") as f:
            manual = [ln.strip() for ln in f if ln.strip() and not ln.startswith("#")]

    global MANUAL_SET
    MANUAL_SET = set(manual)
    counter = Counter()
    for weight, text in collect_texts():
        extract(text, weight, counter)

    manual_set = set(manual)
    ranked = [(w, s) for w, s in counter.most_common() if w not in manual_set and s >= 5]
    auto = [w for w, _ in ranked[:MAX_AUTO]]

    with open(OUT, "w", encoding="utf-8") as f:
        f.write("# 自动生成：build_hotwords.py；手动词表见 hotwords.txt\n")
        for w in auto:
            f.write(w + "\n")

    print("manual %d / auto %d / candidates %d" % (len(manual), len(auto), len(ranked)))
    print("top:", "、".join(auto[:30]))


if __name__ == "__main__":
    main()
