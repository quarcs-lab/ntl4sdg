# Reproducible PDFs. manuscript.pdf and appendix.pdf are tracked in git, so a
# recompile of unchanged sources must give the same bytes, or `git status`
# would show both PDFs modified after every build. pdfTeX otherwise stamps a
# CreationDate, a ModDate and a random trailer /ID into every file. These two
# primitives omit them; nothing on the page changes. latexmk reads this file
# from the repository root, both locally and in the CI build job.
$pdf_mode = 1;
$pre_tex_code = '\pdfinfoomitdate=1 \pdftrailerid{}';
$pdflatex = 'pdflatex %O %P';
