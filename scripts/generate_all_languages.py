            continue

        try:
            count = count_glb_in_tree(owner, repo_name, branch)
            repo_counts[full_name] = count
            scanned += 1
            print(
                f"Scanned {full_name} "
                f"({'private' if repo_data.get('private') else 'public'}): "
                f"{count} GLB files"
            )
        except Exception as exc:
            failed.append(full_name)
            print(f"ERROR scanning {full_name}: {exc}", file=sys.stderr)

    if not scanned:
        raise RuntimeError("No repositories scanned successfully; refusing to publish a chart.")

    OUTPUT.write_text(
        make_svg(repo_counts, len(repos), scanned, failed),
        encoding="utf-8",
    )

    total_models = sum(repo_counts.values())
    print(
        f"SUCCESS: {OUTPUT}; {total_models} GLB files counted; "
        f"{scanned}/{len(repos)} repositories scanned; "
        f"{len(failed)} repositories failed."
    )

    if failed:
        print(
            "WARNING: count may be incomplete for: " + ", ".join(failed),
            file=sys.stderr,
        )


if __name__ == "__main__":
    main()
