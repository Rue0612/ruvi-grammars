# ruvi-grammars

The Tree-sitter grammars of [Ruvi](https://github.com/Rue0612/ruvi)'s catalog, already compiled, so that installing a language needs no C compiler. Linux x86_64 only for now.

There is no grammar code here. The catalog and the script that compiles it live in Ruvi, and [build.yml](.github/workflows/build.yml) runs them at a pinned commit. The design is [Ruvi's decision 0083](https://github.com/Rue0612/ruvi/blob/main/docs/decisions/0083-grammars-come-compiled.md).

## What a release has

- `<grammar>-x86_64-linux.tar.gz`: the compiled parser (`lib/`), its queries (`queries/`) and the licenses of both (`licenses/`).
- `prebuilt.toml`: the address and SHA-256 of each archive. Ruvi keeps a reviewed copy inside its own code and refuses a file that doesn't match, so a file changed here is never opened.

## What is checked before publishing

- Ruvi's commit is on its `main`, so it went through a review.
- Two machines built the same bytes.
- Each archive has only the files above, and the list matches them.
- Each parser imports only a short list of functions for memory and text. This shows a surprise; it doesn't prove that a grammar's author is honest.

## Check a release yourself

Where a file came from:

```sh
gh attestation verify rust-x86_64-linux.tar.gz --repo Rue0612/ruvi-grammars
```

That it is what the source gives, with the commit and the container that are in `build.yml` at the release's tag:

```sh
git clone https://github.com/Rue0612/ruvi && cd ruvi && git checkout <commit>
docker run --rm -v "$PWD:/ruvi" -w /ruvi -e RUSTUP_TOOLCHAIN=1.100.1 rust@sha256:<digest> \
  ./scripts/pack-grammars.sh /ruvi/dist https://github.com/Rue0612/ruvi-grammars/releases/download/<tag>
sha256sum dist/*
```

## Make a release

1. In a pull request, set `RUVI_COMMIT` in `build.yml` to a commit of Ruvi's `main`.
2. After the merge, push a signed tag with the next number: `v1`, `v2`, `v3`.
3. In Ruvi, a pull request copies the release's `prebuilt.toml`. Until then Ruvi doesn't use the new files.

## License

The files of this repository are under [MIT](LICENSE-MIT) or [Apache-2.0](LICENSE-APACHE), at your choice. Each grammar keeps its own license, which is inside its archive.
