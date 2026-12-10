"""The fleet: the two files that say what the clusters are (fleet.yaml) and who may talk to whom (segments.yaml), and the checks that refuse a bad pair.

`jdub fleet check` reads both files, checks each against its schema, then checks what a schema cannot: which programs a cluster really runs, whether every need is met,
whether a flow crosses a segment without an opening, whether a pool may scale, whether a setting names a cloud service, and whether a file has outgrown its limit.
It writes nothing and touches no cluster. docs/dev/FLEET.md says what each rule protects and what has not been tried.
"""
