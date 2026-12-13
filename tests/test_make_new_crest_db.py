#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Tests for the `make_new_crest_db.py` script.

Run them from the root of the repository with:

    $ python -m pytest tests

The last test needs the `ete4` package to be installed.
"""

# Built-in modules #
import os, sys

# Third party modules #
import pytest

# Make the script importable #
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from make_new_crest_db import parse_row, AccessionTSV

# Constants #
vulpe   = ['Main genome', 'Eukaryota', 'A', 'B', 'Vulpe', 'Vulpe cula']
coli    = ['Main genome', 'Bacteria', 'C', 'D', 'Escherichia',
           'Escherichia coli']

###############################################################################
def parse(line):
    """Parse one line of a TSV file given as a string."""
    return parse_row(line.split('\t'), 1)

# The examples from the CREST3 parsing rules #
examples = [
    ("ABC123\tMain genome/Eukaryota/A/B/Vulpe/Vulpe cula\t",           vulpe),
    ("ABC123\tMain genome/Eukaryota/A/B/Vulpe\tVulpe cula",            vulpe),
    ("ABC124\tMain genome/Eukaryota/A/B/Vulpe/Vulpe cula\tVulpe cula", vulpe),
    ("ABC124\tMain genome/Bacteria/C/D/Escherichia/Escherichia coli\t"
     "Environmental sample from fox microbiome",                       coli),
    ("ABC124\tMain genome/Bacteria/C/D/Escherichia\tEscherichia coli", coli),
]

@pytest.mark.parametrize("line, expected", examples)
def test_examples(line, expected):
    acc, taxa = parse(line)
    assert acc  == line.split('\t')[0]
    assert taxa == expected

###############################################################################
def test_wrong_number_of_columns():
    # Two columns are refused #
    with pytest.raises(Exception, match="three columns"):
        parse("ABC123\tMain genome/Eukaryota/A/B/Vulpe")
    # Four columns are refused #
    with pytest.raises(Exception, match="three columns"):
        parse("ABC123\tMain genome/Eukaryota/A/B/Vulpe\tVulpe cula\tExtra")

def test_missing_fields():
    with pytest.raises(Exception, match="accession"):
        parse("\tMain genome/Eukaryota/A/B/Vulpe\tVulpe cula")
    with pytest.raises(Exception, match="taxonomic path"):
        parse("ABC123\t\tVulpe cula")
    with pytest.raises(Exception, match="no real taxon"):
        parse("ABC123\tuncultured\tmarine metagenome")

def test_non_taxa_removed_repeatedly():
    # Both the end of the path and the third column are removed #
    acc, taxa = parse("ABC123\tMain genome/Bacteria/C/D/uncultured\t"
                      "uncultured bacterium")
    assert taxa == ['Main genome', 'Bacteria', 'C', 'D']
    # The words are found regardless of case #
    acc, taxa = parse("ABC123\tMain genome/Bacteria/C/D/Unknown Family\t")
    assert taxa == ['Main genome', 'Bacteria', 'C', 'D']

def test_numbers_and_empty_segments():
    # Numerical segments stay attached to the previous name #
    acc, taxa = parse("AB023970\tMain genome/Bacteria/Peptoclostridium/4/"
                      "[Clostridium] hiranonis\t[Clostridium] hiranonis")
    assert taxa == ['Main genome', 'Bacteria', 'Peptoclostridium/4',
                    '[Clostridium] hiranonis']
    # A name ending in a number is not added twice #
    acc, taxa = parse("AJ784845\tMain genome/Bacteria/Bacillus/"
                      "Bacillus sp. Con a/4\tBacillus sp. Con a/4")
    assert taxa == ['Main genome', 'Bacteria', 'Bacillus',
                    'Bacillus sp. Con a/4']
    # Empty segments such as a trailing slash are skipped #
    acc, taxa = parse("ABC123\tMain genome/Eukaryota//A/B/Vulpe/\tVulpe cula")
    assert taxa == vulpe

###############################################################################
def test_whole_database(tmp_path):
    """
    Build a small database and check that an accession named only to the
    genus is in the `.map` file, even if another sequence goes below it.
    """
    # Needs ete4 #
    pytest.importorskip("ete4")
    # Write the input file #
    tsv = tmp_path / "small_nds.tsv"
    tsv.write_text(
        "SPECIES1\tMain genome/Eukaryota/A/B/Vulpe/Vulpe cula\tVulpe cula\n"
        "GENUS1\tMain genome/Eukaryota/A/B/Vulpe\t\n"
        "QUOTES1\tMain genome/Eukaryota/A/B/Vulpe\t\"Vulpe\" magna\n"
        "\n"
    )
    # Generate the outputs #
    acc_tsv = AccessionTSV(str(tsv))
    tree_path, map_path, names_path = acc_tsv()
    # Parse the outputs #
    names = {}
    for line in open(names_path):
        num, name, smlrty = line.strip().split(',')
        names[num] = name
    acc_to_name = {}
    for line in open(map_path):
        num, acc = line.strip().split(',')
        acc_to_name[acc] = names[num]
    # Check the accessions are on the right nodes #
    assert acc_to_name == {'SPECIES1': 'Vulpe cula',
                           'GENUS1':   'Vulpe',
                           'QUOTES1':  '"Vulpe" magna'}
    # Check the tree file was written #
    assert os.path.getsize(tree_path) > 0
