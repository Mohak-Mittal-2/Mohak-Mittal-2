            partial_repos.append(f"{full} (no line count)")
            path = f"/repos/{urllib.parse.quote(owner)}/{urllib.parse.quote(name)}/languages"
            try:
                languages = api_get(path)
            except Exception as exc:  # keep going; report at the end
                failed.append(full)
                print(f"ERROR scanning {full}: {exc}", file=sys.stderr)
                continue
            if "C++" not in languages and repo.get("default_branch"):
                try:
                    cpp = unreal_cpp_bytes(owner, name, repo["default_branch"])
                except Exception as exc:  # empty repo, no access, etc.: just skip the fallback
                    cpp = 0
                    print(f"C++ fallback skipped for {full}: {exc}", file=sys.stderr)
                if cpp:
                    languages = dict(languages, **{"C++": cpp})
                    print(f"Unreal C++ detected in {full}: {cpp} bytes")
            print(f"Scanned {full} ({'private' if is_private else 'public'}): {len(languages)} languages (no line count)")
        scanned += 1
        for language, byte_count in languages.items():
            totals[language] = totals.get(language, 0) + int(byte_count)

    if partial_repos:
        print("WARNING: line counts incomplete for: " + "; ".join(partial_repos), file=sys.stderr)
    if failed:
        print(f"WARNING: {len(failed)} repositories could not be scanned: {', '.join(failed)}", file=sys.stderr)
    if not scanned:
        raise RuntimeError("No repositories scanned successfully; refusing to publish an empty chart.")

    OUTPUT.write_text(make_svg(totals, len(repos), scanned, private_count, total_glbs), encoding="utf-8")
    if glb_scan_failures:
        print(f"WARNING: GLB counts missing for {len(glb_scan_failures)} repositories: {', '.join(glb_scan_failures)}", file=sys.stderr)
    print(
        f"SUCCESS: {OUTPUT}; {len(totals)} languages; {scanned}/{len(repos)} repos scanned; "
        f"{private_count} private repos visible to token; {total_glbs:,} total 3D models."
    )


if __name__ == "__main__":
    main()
