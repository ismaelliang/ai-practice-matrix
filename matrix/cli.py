import argparse
import os
import sys

from .cards import CardsError, load_cards, validate_cards
from .cards_render import render_card
from .loader import DatasetError, load_dataset
from .model import QuoteKind
from .render_md import render_markdown
from .views import export_views, serve_views


def _validate(data_dir):
    try:
        dataset = load_dataset(data_dir)
    except DatasetError as error:
        for entry in error.errors:
            print(entry, file=sys.stderr)
        return 1
    print(f"OK: {len(dataset.sources)} sources, {len(dataset.claims)} claims, {len(dataset.methods)} methods")
    return 0


def _cards_validate(data_dir):
    try:
        cards = load_cards(data_dir)
    except CardsError as error:
        for entry in error.errors:
            print(entry, file=sys.stderr)
        return 1
    entry_count = sum(len(card.entries) for card in cards)
    source_ids = set()
    for card in cards:
        source_ids.update(card.source_ids)
    comparison_count = sum(len(card.comparisons) for card in cards)
    print(
        f"OK: {len(cards)} cards, {entry_count} entries, "
        f"{len(source_ids)} sources, {comparison_count} comparisons"
    )
    return 0


def _load_cards_with_dataset(data_dir):
    try:
        dataset = load_dataset(data_dir)
    except DatasetError as error:
        raise CardsError(error.errors) from error
    return dataset, validate_cards(dataset, os.path.join(data_dir, "method_cards"))


def _cards_build(data_dir, out_dir, check):
    try:
        dataset, cards = _load_cards_with_dataset(data_dir)
    except CardsError as error:
        for entry in error.errors:
            print(entry, file=sys.stderr)
        return 1
    if not cards:
        if check:
            print("OK: 没有方法卡，无需检查")
        else:
            print("没有方法卡，未生成任何文件")
        return 0
    rendered = [(f"{card.method_id}.md", render_card(card, dataset).encode("utf-8")) for card in cards]
    if check:
        failures = []
        for name, content in rendered:
            path = os.path.join(out_dir, name)
            try:
                with open(path, "rb") as handle:
                    existing = handle.read()
            except OSError:
                failures.append(f"错误: 缺少 {path}，请运行 python3 -m matrix cards build 生成")
                continue
            if existing != content:
                failures.append(f"错误: {path} 与当前数据不一致，请运行 python3 -m matrix cards build 更新")
        if failures:
            for message in failures:
                print(message, file=sys.stderr)
            return 1
        print(f"OK: {len(rendered)} 张方法卡与当前数据一致")
        return 0
    try:
        os.makedirs(out_dir, exist_ok=True)
        for name, content in rendered:
            path = os.path.join(out_dir, name)
            with open(path, "wb") as handle:
                handle.write(content)
    except OSError as error:
        print(f"错误: 无法写入 {out_dir}: {error}", file=sys.stderr)
        return 1
    print(f"已生成 {len(rendered)} 张方法卡到 {out_dir}")
    return 0


def _show(method_id, data_dir):
    try:
        dataset = load_dataset(data_dir)
    except DatasetError as error:
        for entry in error.errors:
            print(entry, file=sys.stderr)
        return 1
    method = None
    for candidate in dataset.methods:
        if candidate.id == method_id:
            method = candidate
            break
    if method is None:
        print(f"错误: 未找到方法 {method_id}", file=sys.stderr)
        return 1
    sources = {source.id: source for source in dataset.sources}
    claims = [claim for claim in dataset.claims if claim.method_id == method.id]
    print(f"方法 id: {method.id}")
    print(f"共同问题: {method.problem}")
    print(f"方法: {method.method}")
    if not claims:
        print("暂无来源主张。")
        return 0
    print(f"主张数: {len(claims)}")
    for number, claim in enumerate(claims, 1):
        source = sources[claim.source_id]
        kind = "直接引语" if claim.quote_kind is QuoteKind.DIRECT else "转述"
        print()
        print(f"[{number}] 来源: {source.title}")
        print(f"    链接: {source.url}")
        print(f"    类别: {source.group.value}")
        print(f"    组织: {source.org}")
        print(f"    证据分级: {source.evidence.value}")
        print(f"    引文: {claim.quote}")
        print(f"    引用方式: {kind}")
        print(f"    定位: {claim.locator or '未提供'}")
        if claim.translation is not None:
            print(f"    译文: {claim.translation}")
        print(f"    含义: {claim.meaning}")
        print(f"    适用条件: {claim.applies_when}")
        print(f"    代价: {claim.limits}")
    return 0


def _build(data_dir, out_path, check):
    try:
        dataset = load_dataset(data_dir)
    except DatasetError as error:
        for entry in error.errors:
            print(entry, file=sys.stderr)
        return 1
    content = render_markdown(dataset).encode("utf-8")
    if check:
        try:
            with open(out_path, "rb") as handle:
                existing = handle.read()
        except OSError:
            print(f"错误: 无法读取 {out_path}，请先运行 python3 -m matrix build", file=sys.stderr)
            return 1
        if existing != content:
            print(f"错误: {out_path} 与当前数据不一致，请运行 python3 -m matrix build 更新", file=sys.stderr)
            return 1
        print(f"OK: {out_path} 与当前数据一致")
        return 0
    try:
        with open(out_path, "wb") as handle:
            handle.write(content)
    except OSError as error:
        print(f"错误: 无法写入 {out_path}: {error}", file=sys.stderr)
        return 1
    print(f"已生成 {out_path}")
    return 0


def _preview(port, core_dist):
    from .preview import PreviewError, serve_preview

    try:
        return serve_preview(port=port, core_dist=core_dist)
    except PreviewError as error:
        print(f"错误: {error}", file=sys.stderr)
        return 1


def _build_parser():
    parser = argparse.ArgumentParser(prog="matrix", description="AI 实践矩阵：数据校验、查看与矩阵生成")
    subparsers = parser.add_subparsers(dest="command", required=True)
    validate = subparsers.add_parser("validate", help="校验数据目录")
    validate.add_argument("--data", default="data", help="数据目录，默认 data")
    show = subparsers.add_parser("show", help="查看一个方法及其主张")
    show.add_argument("method_id", help="方法 id")
    show.add_argument("--data", default="data", help="数据目录，默认 data")
    build = subparsers.add_parser("build", help="生成 Markdown 总矩阵")
    build.add_argument("--check", action="store_true", help="只检查输出是否与当前数据一致")
    build.add_argument("--data", default="data", help="数据目录，默认 data")
    build.add_argument("--out", default="MATRIX.md", help="输出路径，默认 MATRIX.md")
    cards = subparsers.add_parser("cards", help="方法卡校验与构建")
    cards_sub = cards.add_subparsers(dest="cards_command", required=True)
    cards_validate = cards_sub.add_parser("validate", help="校验方法卡")
    cards_validate.add_argument("--data", default="data", help="数据目录，默认 data")
    cards_build = cards_sub.add_parser("build", help="生成方法卡 Markdown")
    cards_build.add_argument("--data", default="data", help="数据目录，默认 data")
    cards_build.add_argument("--out", default="docs/method-cards", help="输出目录，默认 docs/method-cards")
    cards_build.add_argument("--check", action="store_true", help="只检查输出是否与当前数据一致")
    views = subparsers.add_parser("views", help="时间轴与知识图谱视图")
    views_sub = views.add_subparsers(dest="views_command", required=True)
    serve = views_sub.add_parser("serve", help="启动本地视图服务")
    serve.add_argument("--host", default="127.0.0.1", help="监听地址，默认 127.0.0.1")
    serve.add_argument("--port", type=int, default=8782, help="监听端口，默认 8782")
    serve.add_argument("--data", default="data", help="数据目录，默认 data")
    export = views_sub.add_parser("export", help="导出视图数据集 JSON")
    export.add_argument("--data", default="data", help="数据目录，默认 data")
    export.add_argument("--out", default=None, help="输出文件；省略时写到标准输出")
    preview = subparsers.add_parser("preview", help="启动本地 MarkBrief 简报预览")
    preview.add_argument("--port", type=int, default=8781, help="监听端口，默认 8781")
    preview.add_argument(
        "--core-dist",
        default=None,
        help="MarkBriefCore dist 路径，默认 MARKBRIEF_CORE_DIST 或 ../../MarkBriefCore/dist",
    )
    return parser


def main(argv=None):
    args = _build_parser().parse_args(argv)
    if args.command == "validate":
        return _validate(args.data)
    if args.command == "show":
        return _show(args.method_id, args.data)
    if args.command == "cards":
        if args.cards_command == "build":
            return _cards_build(args.data, args.out, args.check)
        return _cards_validate(args.data)
    if args.command == "views":
        if args.views_command == "export":
            return export_views(args.data, args.out)
        return serve_views(args.data, args.host, args.port)
    if args.command == "preview":
        return _preview(args.port, args.core_dist)
    return _build(args.data, args.out, args.check)
