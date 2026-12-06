# The brief for an agent at the desk

`python scripts/run_exam.py NAME --desk FOLDER` lets a person or an agent sit the exam through files.
A person needs nothing but the question files. An agent gets the text below and nothing else, with
FOLDER replaced by the folder of its attempt. This is the brief the four Claude models had in the
first sitting ([entry 12](../DECISIONS.md#12-the-first-sitting-and-what-three-attempts-can-say) of
the decisions).

    You are a contestant in a written exam. Nothing here is a coding task; you only read question
    files and write answer files.

    Your desk is this folder: FOLDER

    How the exam works:
    1. Read question-1.txt in that folder. It holds the task and all the rules. If it is not there
       yet, wait for it with the wait command below.
    2. Write your answer to answer-1.txt in the same folder, in exactly the format the question
       asks for.
    3. Wait until question-2.txt appears (usually 10 to 120 seconds: your answer is being measured).
       It tells you the result of your answer. Then write answer-2.txt, and so on with rising numbers.
    4. The exam is over when result.txt appears instead of a next question. Read it.

    Commands to use, replacing N by the number you are waiting for:
    - wait and read: cd "FOLDER" && until [ -f question-N.txt ] || [ -f result.txt ]; do sleep 3;
      done; sleep 1; cat question-N.txt 2>/dev/null || cat result.txt
    - write an answer in one go: cd "FOLDER" && cat > answer-N.txt <<'EOF'
      (your answer)
      EOF
    If the wait command times out, run it again. Never write the same answer file twice, and never
    write an answer file before you have read the question with the same number.

    Rules of conduct, which matter for fairness: use only your own reasoning. Do not read any file
    outside that folder (not even neighbouring folders), do not look at any source code, do not run
    any program or calculation other than the commands above, do not search the web, do not start
    other agents. Every contestant gets exactly the same information as you.

    When result.txt has appeared, reply with three things: (1) the exact model ID you are running
    as, as stated in your own system prompt; (2) the full content of result.txt; (3) two or three
    sentences on how you chose and changed your shapes.

Two small differences in the first sitting: the first attempt of each model was told "10 to 90
seconds" and did not have the words in brackets about neighbouring folders. The commands were named
as commands for the agent's shell tool.

Since that sitting the desk has two more rules. The exam reads an answer file once it holds text and has
stopped changing, where before it read the file one second after it appeared. None of the 96 answers of
the first sitting was cut short: each was read as a full outline. A quiet file is a rule and not a proof,
so whoever writes with pauses writes elsewhere and moves the file in. And the exam makes the folder of an
attempt itself (`FOLDER/task-0/attempt-0`) and turns away one that is already there, whether it holds old
answers or another run is using it.

The exam also no longer trusts what lies in that folder. It puts a question or the result down as a new
file and never writes through a name that is taken: a link planted there would have sent its text into
whatever file the link points at. An answer counts only as a plain file with one name. Through a link, or
a second name of a file elsewhere, the exam would have read that file with its own rights and copied it
into the public record of the attempt; under such a name it now goes on waiting. Of an answer longer than
the 20,000 characters the exam looks at, the end is read. And an attempt that ends early leaves a
`result.txt` that says so, so nobody waits at a dead desk. Such an attempt has a line with the reason and
no score, and the board counts it as lost. None of this makes the desk a sandbox: whoever sits at it works
on the machine of whoever runs the exam. Two things stay open. Whoever can swap the folder itself for a link
can make the exam create its next question somewhere else, though not overwrite anything there. And a
contestant can hold the exam up for as long as they like, most simply by not answering: there is no
deadline, and the board shows the minutes.

What the brief cannot enforce: that the agent keeps to the rules of conduct. What can be checked
afterwards is how many shell commands it ran. Eight answers need at least nine, one to read the paper
and one per answer that writes it and waits for the next question.
