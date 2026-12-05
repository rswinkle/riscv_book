
DOCS = info.adoc ch0.adoc ch1.adoc ch2.adoc ch3.adoc ch4.adoc ch5.adoc ch6.adoc ch7.adoc refs.adoc

.PHONY: all html pdfbook htmlbook epubbook kdp clean

all: pdfbook htmlbook epubbook

html: ${DOCS}
	asciidoctor ${DOCS}
	mv *.html build/

pdfbook: ${DOCS}
	asciidoctor-pdf -a is_pdf book.adoc -o riscv_book.pdf

# KDP paperback interior. Does not replace the A4 web PDF.
kdp: ${DOCS} kdp-theme.yml backcover.adoc
	mkdir -p kdp
	asciidoctor-pdf -a is_pdf -a kdp -a media=prepress -a pygments-style=bw -a pdf-theme=kdp-theme.yml book.adoc -o kdp/interior.pdf
	asciidoctor-epub3 book.adoc -o kdp/kindle.epub
	python3 kdp/fix_linenums.py kdp/kindle.epub
	pages=$$(pdfinfo kdp/interior.pdf | awk '/^Pages:/ {print $$2}'); \
	python3 kdp/make_cover.py --pages $$pages \
		--line1 "RISC-V" --line2 "Assembly Programming" --spine "RISC-V Assembly Programming" \
		--backcover backcover.adoc \
		--cover kdp/cover.pdf --kindle kdp/kindle-cover.jpg --preview kdp/cover-preview.png

htmlbook: ${DOCS}
	asciidoctor book.adoc -o riscv_book.html

epubbook: ${DOCS}
	asciidoctor-epub3 book.adoc -o riscv_book.epub
	python3 kdp/fix_linenums.py riscv_book.epub

clean:
	rm riscv_book.pdf
	rm riscv_book.epub
	rm riscv_book.html
	rm build/*.html
	rm build/*.pdf

