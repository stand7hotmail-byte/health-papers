import fetch_papers


def test_parse_esummary():
    xml = '''<eSummaryResult>
<DocSum Id="12345"><Item Name="Title" Type="String">Test Paper Title</Item><Item Name="FullJournalName" Type="String">Test Journal</Item><Item Name="PubDate" Type="String">2026 Jan</Item></DocSum>
</eSummaryResult>'''

    result = fetch_papers._parse_esummary(xml)
    assert result[0]["pmid"] == "12345"
    assert result[0]["title"] == "Test Paper Title"
    assert result[0]["journal"] == "Test Journal"
    assert result[0]["pub_date"] == "2026 Jan"