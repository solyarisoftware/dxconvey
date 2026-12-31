---
document_type: "design"
completeness: "partial"
completeness_scope: "Documentation staging, inspection and explicit publication gates."
verification: "Local staging script and public-boundary regression tests."
limitations: "Not a complete package release procedure; release metadata and target acceptance are separate gates."
---

# Preparing documentation for publication

Documentation is prepared in a separate staging directory before a maintainer decides
whether to publish it. Building a tree does not upload files, create a release or grant
permission to copy it into a publication destination.

## Build and inspect

From a source checkout containing the documentation and build tools:

```bash
python3 tools/build_public_docs.py --check
python3 tools/build_public_docs.py --out staging-docs
```

`--check` compares the three generated references with their generators. It does
not write files or validate the rest of the documentation.

`--out` builds a separate tree. Choose a new or empty directory. The script
refuses the source root, the reserved publication clone and its subdirectories.
It regenerates the references, selects instrument and tool documents, strips
non-public passages and writes an index. Collection studies and captured personal
patch output are not selected.

For the example above, open `staging-docs`, then its `docs` subdirectory.
Start with `README.md` there: it is the documentation index, not the distribution README. Check the staged text,
relative links, completeness metadata, cited versions and remaining limits. Run the boundary and build
tests as well as the generated-document checks. Automated word scans are guards, not a
substitute for reviewing the actual text.

## Publication is a separate decision

Review the exact diff and obtain explicit approval for its destination and action before
copying, committing or uploading anything. A documentation approval does not approve code
transfer, release metadata, archives, announcements or a separate website update.

Prepare README and licence metadata for the actual distribution, and validate installation
and final target acceptance independently. No version number or successful build alone
establishes that a release exists. Record the approved files, action and validation results
in the same change that touches the publication clone. Before each operation,
record the particular action, who approved it and when. Copying, committing,
pushing and a website update are separate actions; approval of one does not
approve the others.


