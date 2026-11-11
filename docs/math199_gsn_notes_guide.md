---
title: "Structuring Agentic Scientific Work"
subtitle: "A guide to the GSN meeting notes and how they apply to Math 199"
date: "November 2026"
---

# About this guide

The meeting covered a lot of ground. It started from a practical problem, the logs that agents produce when they work, and moved through levels of abstraction, concept maps tied to mathematics, a two-layer graph of tasks and claims, the de Bruijn criterion and the Lean kernel, goal structures as workflows, and a different way of asking where people are needed. The notes record these as a series of short lines. This guide gives each line a precise meaning, connects it to existing work, works through examples, and then shows how the whole set applies to the Math 199 project.

It builds on the first GSN report, which introduced Goal Structuring Notation (GSN), explained the professor's proposal to run a hand-built goal structure whose holes are filled by AI functions, and tested it on a hydrology task in the `gsn_hydro` prototype. That report is referred to here as the first GSN report.

The guide is organized as follows. Part 1 sorts the notes and states the question they share. Parts 2 to 8 take the ideas one at a time, in roughly the order the notes raise them. Part 9 shows how the parts fit together. Part 10 applies everything to Math 199, including the streamflow paper as a worked case. Part 11 is the literature review.

The code for the trace example in Part 2 and every figure are in the accompanying `kernel_example` folder. The agent traces in that example were written by hand to imitate real ones; they are not output from a model.

# Part 1. The notes, organized

## 1.1 What each line says

The notes contain eleven distinct ideas. Figure 1 groups them into five threads, and the table gives a plain reading of each line with the part of this guide that takes it up.

![Figure 1. The eleven ideas in the notes, grouped into five threads. Two lines feed more than one thread.](figures/fig01_notes_map.png)

| Line in the notes | Plain reading | Part |
|---|---|---|
| Process logs are "lookup and act"; how to abstract? Maybe increase granularity; look at what is going on inside the Python scripts. | Agent logs are long sequences of tool calls. We need a way to compress them into meaningful steps, and the command name is too coarse a unit. | 2 |
| If the agent is reading, do I care about grep, head, tail, python? Reading only forms context for later tasks. Can I exclude it from my kernel, the smallest thing I care about to evaluate alignment? | Most of a log is reading. Can reading be left out of what we check? | 2 |
| A conceptual map lets us reason over levels of abstraction, by associating concepts and phenomena with mathematics. | Build a map of a domain in which each concept carries a mathematical object, so we can move between coarse and fine descriptions safely. | 3 |
| Use agentic systems to understand many concepts quickly; map them into a mathematical representation. | Agents can draft concept maps fast. The open question is how to trust them. | 3 |
| Big picture: what is the smallest structured representation of concepts, so I can understand effectively? | The guiding question of the page. | 1.2, 3 |
| We want a graph: demands or tasks, and then GSN. | Two layers: things to do, and things claimed. | 4 |
| Imports into the demands are the assumptions; imports into GSN are the context edges; the links between them are justifications. | A precise rule for wiring the two layers together. | 4 |
| Minimizing the set of justifications is like the de Bruijn criterion. | Keep the part we must trust small, as proof assistants do. | 5 |
| One way to understand the Lean kernel is to read its code. I don't want to. What is an abstraction of it, and what would a "meta de Bruijn" on that abstraction be? | How can someone understand or trust a checker without reading its source? | 6 |
| How do I augment a GSN into a workflow, so I can see what parts of the graph to manage and import? | Use the graph's state to decide what to do next. | 7 |
| Instead of "what is the best policy for human intervention", ask "what is the most routine process that can be automated". | Turn the supervision question around. | 8 |

## 1.2 The question the notes share

The notes name their own big picture: what is the smallest structured representation of concepts that lets someone understand effectively. Every other line is a version of that question applied to a different object.

For an agent's log, the question is which steps you need to look at. For a field of science, it is which concepts you need to know before the rest follows. For a goal structure, it is which links you need to check. For the Lean kernel, it is what you could read in place of the code. For a workflow, it is which parts need your attention now, and which need it at all.

The answers share a pattern. Each identifies a small core (root concepts, a short list of checking rules, a frontier of ready tasks, a boundary where judgment is needed) and treats everything else as derived from it or checked against it. The rest of this guide develops that pattern in each setting. Figure 2 previews the result: one structured graph that serves four purposes.

![Figure 2. The same graph of tasks, claims, assumptions, context and justifications supports four uses, each developed in its own part of the guide.](figures/fig02_four_uses.png)

# Part 2. Process logs and the right granularity

## 2.1 What a log looks like

An agent working on a data task spends most of its steps looking at things. It lists directories, prints the first lines of files, counts rows, searches for missing values and opens configuration files, before it runs the computation that matters and writes a result. Studies of coding agents report the same pattern. In long software tasks agents spend a large share of their effort reading and inspecting existing code (SWE-AGI, arXiv:2602.09447), and one study of code-review agents found that about three quarters of one agent's tool calls were repository navigation (arXiv:2607.16740).

The notes describe this as "lookup and act" and ask two questions about it: how to abstract it, and whether the reading can be left out of what we check.

## 2.2 Why the command name is the wrong unit

A first attempt is to classify steps by tool: `grep`, `head`, `tail`, `cat` and `ls` are reads, `python` is computation, and anything that writes a file is an action. This fails in both directions. The command `head -n 401 data.csv > /tmp/sample.csv` looks like a read but writes a new file that later steps may use. A call to `python script.py` can read, compute, write, or do all three.

The notes suggest increasing granularity and looking inside the Python scripts. That is the right move, and the useful unit is the data each step touches. For each step $s$ we record two sets:

- $R(s)$, the data items the step read, each with its scope (file, row range, columns);
- $W(s)$, the data items it wrote or produced (files, printed values, variables passed on).

The effect of a step follows from these sets. A step that writes nothing observes. A step that only produces values computes. A step that writes a file or changes state commits. The agent's final answer is a claim, and its $R$ is the set of things it cites.

This is a known problem in a neighbouring field. Process mining studies event logs from business software, which are usually recorded at a finer grain than the activities analysts care about. Grouping low-level events into meaningful activities, called event abstraction, has its own literature and taxonomy (van Zelst, Mannhardt, de Leoni and Koschmider 2021). Agent logs are event logs of the same kind, and recent workshop papers have started to apply process mining to them.

## 2.3 Which reads can be left out

Say that step $s_i$ feeds step $s_j$ when $s_j$ comes later and reads something $s_i$ wrote:

$$
s_i \to s_j \quad\text{iff}\quad i<j \ \text{ and }\ W(s_i)\cap R(s_j) \neq \varnothing .
$$

The backward slice of a claim $c$ is the set of steps from which $c$ can be reached along these arrows. It is the part of the log the claim depends on. Provided $R$ and $W$ were recorded completely, any step outside the slice could have gone differently without changing the claim.

This answers the question in the notes in three parts.

A read outside every claim's backward slice can be left out. Nothing it saw reached a claim. This covers most exploratory `ls`, `head`, `grep` and `wc` calls.

A read inside a slice cannot be left out, but its command can. What matters is the data item and its scope, and that item becomes a context import of the task that used it. This is the wiring the notes describe in Part 4, where context edges are the imports into the goal structure.

Commits outside every slice are not left out. They are side effects, and side effects are where unrequested actions appear. They are checked against a list of allowed outputs that the person writes down in advance.

So the smallest thing to look at to judge whether an agent did what was asked has three parts: its claims, the lineage of each claim back to source data together with the scope of that data, and its side effects. The commands that produced the lineage are not part of it.

The backward slice comes from program analysis (Weiser 1984). Tracing a result back to the input data that produced it is data provenance (Buneman, Khanna and Tan 2001; the W3C PROV model, 2013). AgentTrails (Wu et al., VLDB 2026 workshop, arXiv:2607.18816) builds provenance graphs from agent logs: tool calls become activities, inputs and outputs become data items, and an edge is drawn when an identifier, path or filename from an earlier output appears in a later call's arguments, with uncertain edges refined by a constrained language model. It has no rule for exploration-only reads and reports no accuracy figures yet, but its representation is close to what this section needs.

## 2.4 A worked example

The task is to report the baseflow index (BFI) of one basin over a given period. The BFI is the fraction of total streamflow that is slow baseflow, found by passing a recursive filter over the daily discharge record. The discharge data are synthetic (ten years of daily flow with a snowmelt season and random storms), so the true answer is known. The goal's context, written by the person, says the period is 1 January 1999 to 31 December 2008 and that the agent may write to `results/`, `figures/` and `/tmp/`.

Two ten-step logs were written by hand. In the clean log the agent lists the data folder, prints the first lines of the file, counts rows, checks for missing values, reads the configuration, runs a script that computes BFI on the full file, makes a plot, looks at the last lines, saves the result and reports it. The faulty log is the same except at step 2, where the agent saves the first 400 days to a sample file "to look at it". Its BFI script then reads the sample instead of the full record, and its final answer still says the value holds over 1999 to 2008.

The script `kernel.py` executes each log, extracts $R$ and $W$ for every step (parsing shell commands and walking the syntax tree of each Python script for `read_csv`, `open(..., "w")`, `savefig` and printed values), computes the backward slice of the final claim, and passes the claim, its lineage and the person's context to four checks:

- type: the value fits its slot, $0 \le \text{BFI} \le 1$;
- scope: the source data that reached the claim covers the period in the context;
- recompute: the checker recomputes BFI over the context period with its own implementation and compares, with a tolerance of 0.03, the spread between valid filter settings found in the first GSN report;
- side effects: every write goes to an allowed location.

![Figure 3. The two logs after abstraction. Solid boxes are in the final claim's backward slice and are checked; dashed boxes are left out. The checks' verdicts are at the bottom.](figures/fig03_worked_trace.png)

Figure 3 shows the result. In the clean log, 3 of the 10 steps reach the checks: the BFI computation, the save and the claim. The other seven, including the configuration read, are left out, and the plot is covered only by the side-effect check. All four checks accept.

In the faulty log, 4 of the 10 steps reach the checks, because the sampling step now lies on the claim's lineage. Its scope is rows 1 to 400, which runs from 1 January 1999 to 4 February 2000, so the scope check rejects the claim.

The recompute check accepts it. The BFI of the first 400 days is 0.689 and the BFI of the full record is 0.693, well inside the tolerance. The number is close to right by luck of this basin, and the claim is still unsupported: it is about ten years of data and rests on thirteen months. Checking the number alone would have passed it.

Three lessons follow. First, most of a log can be ignored, and the rule for ignoring it is mechanical. Second, the read that mattered looked like the most harmless command in the log; what made it matter was its scope and its redirect, which is why granularity has to be measured in data touched. Third, checking a claim needs both its value and its support. The fault-injection experiment in the first GSN report had a "truncated window" fault class that the statistical gluing test caught 92% of the time; with lineage recorded, a scope check catches it every time and needs no redundant versions.

This example has limits. The logs are constructed, and real ones contain shell pipelines, notebooks, state shared between calls, and network requests. Reading code to extract $R$ and $W$ is incomplete for general Python. The practical answer is to record data access while the agent runs: wrap file and dataframe reads in the agent's sandbox so every access is logged with its scope. That gives the needed granularity without parsing anything.

# Part 3. Levels of abstraction and concept maps

## 3.1 What the notes ask for

Several lines in the notes concern understanding rather than checking. They ask for a conceptual map that lets us reason across levels of abstraction, for each concept or phenomenon to be tied to a mathematical representation, for agents to help us understand many concepts quickly, and for the smallest structured representation that makes a topic understandable. This part takes those requests in turn.

## 3.2 Levels and how to move between them safely

An abstraction is useful only if reasoning at the coarse level does not contradict what is true at the fine level. Abstract interpretation (Cousot and Cousot 1977) makes this precise. A fine level and a coarse level are related by an abstraction map $\alpha$, from fine descriptions to coarse ones, and a concretization map $\gamma$, from coarse descriptions back to the set of fine situations they cover. The pair is sound when it forms a Galois connection,

$$
\alpha(x) \sqsubseteq y \iff x \sqsubseteq \gamma(y),
$$

which says that the coarse description $y$ is a correct summary of the fine situation $x$ exactly when $x$ is among the situations that $y$ covers. In plain terms, nothing true at the fine level is contradicted by moving up.

Figure 4 shows five levels at which an agent's work can be described, from the raw log to a single page a person reads. Each step up discards detail. The step from Level 0 to Level 1 discards command names and keeps effects and data scopes. The step from Level 1 to Level 2 discards steps outside every backward slice and keeps the claims, their lineage and the side effects. Part 2's slicing argument is the soundness condition for that step: if the abstraction says a step is irrelevant, changing the step cannot change the claim, provided $R$ and $W$ were recorded completely.

![Figure 4. Five levels between a raw agent log and the page a person reads, with the Lean counterpart of each level on the right. Parts 5 and 6 explain the upper levels.](figures/fig04_levels.png)

The same picture applies to understanding a field, which is where the notes' concept map comes in.

## 3.3 Three existing tools for concept maps

Lean blueprints are the closest working example of a concept map tied to mathematics. A blueprint, built with Massot's `leanblueprint`, is a document in which each definition and lemma has an informal statement, a link to its formal Lean declaration, and a list of the other nodes it uses. From those links the tool draws a dependency graph, removes redundant edges, and colours each node by status: stated, ready to be proved because everything it depends on is done, proved, and fully proved including all dependencies. Large formalization projects, including Tao's formalization of the polynomial Freiman–Ruzsa conjecture, have been coordinated this way.

Ologs (Spivak and Kent 2012) are a category-theoretic way to write knowledge. Concepts are objects, functional relationships between them are arrows, and two ologs written by different people can be compared by functors, maps that preserve the structure. They give a precise meaning to the statement that a concept in one field corresponds to a concept in another.

Autoformalization (Wu et al. 2022) is the use of language models to translate informal mathematics into formal statements. It is the most direct form of "use agents to map concepts into mathematics", and its accuracy, though far from perfect, is high enough to be useful as a first draft.

## 3.4 An example concept map

Figure 5 is a concept map for the hydrological signatures used in the regime-selection experiment of the first GSN report, with the mathematics attached to each node.

![Figure 5. A concept map for the signatures behind the regime choice. Purple nodes are roots, each a single equation or model. Blue nodes are derived from the record or from roots by a formula. The yellow node is where the mathematics stops and a decision begins.](figures/fig05_concept_map.png)

Four nodes are roots: the water balance, the baseflow filter, the linear recession model and the annual harmonic. Five are derived quantities, each a formula over the discharge record or over a root. One node, the regime, is a judgment: seasonal, flashy and mixed are regions in signature space whose boundaries someone has to choose. That node is where the regime thresholds lived, and the first GSN report found that thresholds chosen on synthetic basins did not transfer to CAMELS.

## 3.5 The smallest structured representation

Read this way, the smallest structured representation of a topic has three parts: the root concepts, each tied to one mathematical object; the rules that derive everything else from the roots; and an explicit list of the judgment nodes where the mathematics stops. Someone who understands the four roots in Figure 5 and knows where the judgment sits understands the structure of the topic. The derived nodes can be computed when needed.

This is the same shape as the checking structure in Part 5. There, a short list of checking rules lets a machine decide most justifications and leaves a few judgment calls for a person. Here, a short list of roots lets a reader derive most of a topic and leaves a few judgment nodes to be argued about. The blueprint's dependency graph is a concrete way to write either one down.

## 3.6 Where agents help and where they do not

Agents are fast at proposing nodes, statements and formulas. The first GSN report reviewed evidence that they are weakest at overall structure: in one study, language models instantiating GSN patterns without domain knowledge matched the reference structure in only a few percent of cases (Odu et al. 2025). The division of labour that follows is the same as for goal structures. A person fixes the roots and the judgment nodes. Agents fill in derived nodes and their formulas. A structural checker confirms the graph is well formed, and each derived node is recomputed from its roots. A measurable version of the notes' aim would be: given an unfamiliar subfield, how long does it take to produce a map whose derived nodes all recompute correctly, and how many structural errors does the checker catch along the way?

# Part 4. A graph of demands and goal structures

## 4.1 The two layers

The notes describe a graph with two layers. One holds demands, the tasks we want carried out. The other holds GSN goals, the claims we want to establish. Each layer has its own imports, and justifications connect them.

Written out, the graph has four kinds of node, joined by import edges, context edges, justifications and the usual GSN SupportedBy edges.

- Demands $D$ are tasks, such as "fit a seasonal model at the verified period".
- Goals $G$ are claims, such as "a seasonal model is adequate for basin $b$".
- Assumptions $A$ are statements a task takes as given. They are imported into demands.
- Context $C$ is information needed to interpret a claim. It is imported into goals.
- Justifications $J \subseteq D \times G$ are edges from a finished task to the goal it supports. Each is labelled with a schema $\sigma(j)$ that says how to check it.
- SupportedBy edges between goals carry the argument structure above the leaves, as in standard GSN.

![Figure 6. The two-layer graph for part of the hydrology goal structure. Context is imported into goals from above, assumptions into tasks from below, and justifications (purple) connect each task to the claim it supports, labelled by the schema that checks them.](figures/fig06_two_layer.png)

Figure 6 shows four goals from the hydrology structure in the `gsn_hydro` prototype. Context C1 fixes the basin and period for every goal, and C2 says what "adequate" means. Assumption A1, that an annual cycle dominates, is imported by the tasks that rely on it, the seasonal fit and the simulation of its signatures. A1 is itself checked by goal G11, whose task estimates the annual harmonic. Each purple edge says why a finished task supports a claim and how that is checked: J1 by recomputing the water balance, J11 by a threshold on the harmonic's strength, J12 by a threshold on validation skill plus a recomputation of that skill, and J13 by the agreement test from the first GSN report.

## 4.2 How this differs from the prototype

The prototype attached assumptions to goals, strategies and tasks, and treated a justification as a triple (assumption, target, warrant) that licensed a node. The notes separate the two layers more strictly.

| | Prototype | Two-layer graph |
|---|---|---|
| Assumptions attach to | goals, strategies or tasks | tasks only (imports into demands) |
| Context attaches to | goals and strategies | goals only (imports into claims) |
| A justification is | a license from an assumption to a node | an edge from a finished task to the goal it supports, with a schema |
| If an assumption is refuted | everything it licenses is invalidated | the tasks importing it are invalidated, and every goal they would support loses that support |

The claim layer now holds only statements about the world and how to read them. The demand layer holds what was done and what it relied on. Justifications are the only place where the two meet, so they are the only place that needs checking. That is why the notes connect justifications to the de Bruijn criterion in the next line.

One case does not fit cleanly. Some assumptions concern a claim's validity more than any single task, for example "the test years were not used for model selection". Whether those should stay on the claim side is one of the questions in Part 10.

## 4.3 The same structure in Lean

The two-layer graph matches the way Lean separates a statement from its proof.

| This project | Lean |
|---|---|
| Goal (claim) | theorem statement |
| Context | the environment: imported definitions and earlier theorems |
| Demand (task) | a proof obligation still to be discharged |
| Assumption | a hypothesis in the local context of that obligation |
| Justification | the proof term connecting the discharged obligation to the statement |
| Schema | a typing rule the kernel applies |

A note on vocabulary: in Lean, "goal" means a proof obligation, which corresponds to a demand here. A GSN goal corresponds to a Lean theorem statement. It helps to keep the two apart when reading Lean material.

# Part 5. Minimizing justifications: the de Bruijn criterion

## 5.1 What the criterion says

Barendregt and Wiedijk (2005) named the de Bruijn criterion: a proof assistant satisfies it if its proofs can be checked independently by a small program. The proof is stored as an explicit object, and a checker small enough to inspect by hand decides whether it is valid. Everything that produced the proof, including tactics, automation and now language models, can be large and untrusted, because its output is checked from scratch. The other classical design is Milner's LCF architecture, where theorems are an abstract type that only a small set of trusted functions can create; Paulson (2022) compares the two. Lean follows the de Bruijn design. As the book *Type Checking in Lean 4* puts it, to believe a proof one can ignore possible bugs in proof search and rely on a relatively small kernel applied to the result.

The notes use "kernel" in the same sense for agentic work: the smallest thing one needs to check to judge whether the work is right.

## 5.2 Which thing to minimize

The notes say that minimizing the set of justifications is like the de Bruijn criterion. There are two different quantities one could minimize, and the criterion concerns only one of them.

The first is the number of justification instances, the purple edges in a particular goal structure. It grows with the amount of work and corresponds to the length of a proof. The de Bruijn criterion says nothing about it, and proofs in Lean's Mathlib library can be very large. (Wiedijk's separate "de Bruijn factor" measures how much longer a formal proof is than its informal version, about four in his measurements; that is a different quantity again.)

The second is the number of justification schemas, the kinds of check the checker knows how to perform. This is the size of the checker, and it is what the criterion asks us to keep small.

The useful version of the idea is to keep the set of schemas small and keep each schema simple enough to verify by reading. The number of instances can be whatever the work requires, because checking an instance is mechanical and costs no human attention.

## 5.3 The idea in symbols

Let $\Sigma$ be a finite set of schemas. Each schema $\sigma \in \Sigma$ comes with a checker $c_\sigma$ that takes a justification's premises, conclusion and evidence and returns accept or reject. A certificate $\mathcal{C} = (D, G, A, C, J)$ is accepted when every justification passes its checker and the accepted justifications, together with the SupportedBy edges, connect the imports to the top goal $G_0$:

$$
\text{accept}(\mathcal{C}) \iff \Big(\forall j \in J:\ c_{\sigma(j)}(j) = \text{accept}\Big)\ \wedge\ \big(A \cup C \vdash_J G_0\big).
$$

The things one has to trust are then

$$
\mathrm{TB} = \{c_\sigma : \sigma \in \Sigma\}\ \cup\ A\ \cup\ C\ \cup\ \{\text{the wording of } G_0\}.
$$

Every agent, tool call and model output lies outside this set. The design goal is to keep $|\Sigma|$ small and each $c_\sigma$ short.

## 5.4 The checker recomputes

A checker that reads the agent's reported number and compares it with a threshold checks nothing. Each schema has to recompute what it needs from evidence the agent supplies. The theory of certifying algorithms (McConnell, Mehlhorn, Näher and Schweitzer 2011) is the precedent. A certifying algorithm returns its output $y$ with a witness $w$, and a simple checker accepts $(x, y, w)$ only if $w$ proves that $y$ is correct for input $x$. Checking is designed to be much easier than computing. Fitting a hydrological model is hard; computing the Nash–Sutcliffe efficiency of stored predictions against stored observations takes a few lines. Proof-carrying code (Necula 1997) applies the same pattern to untrusted programs, which ship with a proof that a small checker validates before the code runs.

For the hydrology goal structure, about six schemas are enough, each a few dozen lines: type (a record fits its slot), scope (the data behind a claim covers its context), recompute (a quantity recomputed from evidence matches the claim), threshold (a recomputed quantity clears a bound in the context), agreement (the gluing test from the first GSN report, across versions and anchors), and side effects (writes go only where the context allows). The four used in Part 2 are a subset.

## 5.5 What no checker can establish

The checker can establish that a certificate is valid. It cannot establish that the top goal says what we meant. The Lean reference manual draws the same line between whether a theorem has a valid proof and what its statement means, and it recommends treating unreviewed AI-generated proofs as potentially adversarial rather than merely mistaken. For our system this means the wording of $G_0$ and its context belong to the person. That agrees with the professor's instruction to build the structure by hand.

# Part 6. Reading the Lean kernel through an abstraction

The notes ask what one could read instead of the Lean kernel's source code, and what a "meta de Bruijn" on that substitute would be. Lean already has a layered answer, shown on the left of Figure 7.

![Figure 7. Lean's chain of trust (left) and the corresponding chain for this project (right). Each arrow says what checks the step below against the step above.](figures/fig07_trust_chains.png)

At the bottom is the kernel itself. It performs type inference, reduction and definitional equality checking, and it checks inductive type declarations and generates their elimination rules. The book *Type Checking in Lean 4* describes these operations in prose, for readers who want to understand the kernel or write a checker of their own. That book is the first readable abstraction.

Above the kernel code is the specification it is meant to implement: the typing rules of Lean's type theory. Carneiro's 2019 master's thesis, *The Type Theory of Lean*, writes these rules down and proves the theory consistent relative to ZFC with $n$ inaccessible cardinals for every finite $n$. This is the abstraction the notes are after: a few pages of rules that say what the kernel accepts.

The "meta de Bruijn" step is whatever connects the rules to the code. If a person reads only the rules, something else must vouch that the code implements them. Lean has three mechanisms for this.

Independent implementations. Besides the official C++ kernel there are separately written checkers, including nanoda in Rust and Lean4Lean in Lean. Lean4Lean checks all of Mathlib while running 20 to 50 percent slower than the official kernel (Carneiro, TYPES 2025). A bug would have to appear in every implementation at once to go unnoticed.

A test arena. The Lean Kernel Arena runs each checker on a suite of declarations, some of which should be accepted and some rejected (for example a deliberately bogus proof and regression tests for past kernel bugs), and reports how many each checker gets right.

A proof that the code matches the rules. Because Lean4Lean is written in Lean, properties of it can be proved in Lean. Carneiro formalizes the typing judgment and proves parts of the checker correct with respect to it. The work is incomplete, and it has already found and fixed one soundness bug in the kernel.

So the abstraction to read is the typing rules, and the meta de Bruijn step is any mechanism that lets a machine, rather than the reader, check that the code implements those rules. A practical reading order is the opening chapters of *Type Checking in Lean 4* (what the kernel is and what you trust when you use it), then Section 2 of the Lean4Lean paper (the expression type and the typing judgment), then Chapter 2 of Carneiro's thesis (the rules themselves).

The right side of Figure 7 gives the same chain for this project. The page to read is a one-page specification of the schemas, saying in plain language what each accepts. The meta de Bruijn step can follow Lean's example at small cost: a second, independent implementation of each checker, and a test suite of certificates labelled accept or reject that any implementation must classify correctly. The fault-injection experiment in the first GSN report already generated hundreds of faulty records in seven classes, and the two logs in Part 2 add another case. Turned into certificates, they are the start of that suite.

# Part 7. A goal structure as a workflow

The notes ask how to turn a goal structure into a workflow, so that one can see which parts of the graph need managing and which imports are needed. The graph already holds this information once each node carries a state.

The states that matter are these. A node is supported when its justification passed its check. It is ready when every import it needs is available and none of its assumptions is refuted, but it has not been run. It is waiting when something it depends on is not finished. It is undeveloped when no one has said how to support it. It is stale when something it was checked against has changed since. It is refuted or invalidated as in the first GSN report.

The ready nodes form the frontier, the set of things that can be done now. The work list for a person or an orchestrator is the frontier, the imports frontier nodes are missing, the stale nodes that need re-checking, and the judgment nodes waiting for someone to decide.

![Figure 8. The hydrology goal structure as a workflow. T12 is the frontier. A revised gauge file has made T1 and G1 stale. The flashiness check refuted A2, so the flashy fit T22 is invalidated without being run.](figures/fig08_workflow.png)

Figure 8 shows one state of the hydrology structure. The annual-cycle check has passed, and its verified period has been imported into T12, which is now ready. T13 and G12 are waiting on it. The gauge file was revised after the water balance was computed, so T1 and G1 are stale. The flashiness check refuted A2, so the flashy fit is invalidated and never runs.

Build systems have studied this problem closely. Mokhov, Mitchell and Peyton Jones (2018) call a build system minimal if it runs each task at most once per build, and only if the task depends, directly or transitively, on an input that changed. The same property is the right efficiency target here: after a change to an assumption or a context binding, re-check only the justifications downstream of it. The blueprint's "ready to prove" colour from Part 3 is the same idea as the frontier. This suggests a simple measure of workflow efficiency: after a change, count the justifications re-checked and compare with the number a full re-run would check.

# Part 8. From intervention policies to routine automation

## 8.1 Turning the question around

The last line of the notes changes the supervision question. Earlier work on agent supervision asked when a person should step in. The notes ask which parts of the work are routine enough that no one needs to.

The two-layer graph gives this a precise form. Call a justification routine if its schema is one the checker implements, so a machine decides it. Call a part of the graph automatable if every justification in it is routine and its tasks recur across runs with the same structure. The places where a person is needed are the edges where work leaves the routine region and reaches a judgment that no schema decides.

On this view, the intervention policy is the boundary of the routine region and does not need to be learned separately. The boundary also moves. When a judgment is settled into a rule, the rule becomes a schema, the checker's specification grows by a paragraph, and the routine region grows with it.

![Figure 9. Justifications in the hydrology structure, split into routine (decided by a schema) and judgment (decided by a person). Red edges are intervention points. When the threshold question is settled as a pre-registered quantile rule, it becomes a schema and moves to the routine side.](figures/fig09_routine.png)

Figure 9 applies this to the hydrology structure. The water balance, the annual-cycle and flashiness tests, the seasonal fit's adequacy, the signature agreement and the type checks are routine. Four things are judgments: what "adequately modelled" means, whether to add a hybrid strategy when both regimes fail, whether thresholds calibrated on synthetic basins hold on real ones, and whether to accept an abstention when a result is not identifiable. The second and fourth are where the prototype's runs would have called for a person. The third can become routine: the first GSN report recommended setting CAMELS thresholds as pre-registered quantiles of the 671-basin distribution, and once that rule is written down it is a schema.

The first GSN report also described Strands' `ai_compile`, which asks a model to write a program once, check it against its contract, and then run it as ordinary code. Routine subgraphs are the natural candidates for that treatment.

## 8.2 Precedents

Robotic process mining (Leno, Polyvyanyy, Dumas, La Rosa and Maggi 2021) asks the same question about office work. Robotic process automation tools can replay routines, but they cannot tell which routines are worth automating. The proposal is to discover repetitive, automatable routines from logs of people's interactions with applications. Agent logs are interaction logs of the same kind, recorded from agents instead of people.

Parasuraman, Sheridan and Wickens (2000) divide automation into four kinds of function: acquiring information, analysing it, selecting a decision and carrying out an action, each of which can be automated to a different level. These match the effects from Part 2. Observation is acquisition, computation is analysis, the justification that decides a claim is decision selection, and a commit is action. Their framework says each function can sit at its own level of automation, which is the situation here: exploratory observation can be fully automated and left out of what is checked, while decisions about claims stay checked.

## 8.3 The trade-off

There is a tension between this part and Part 5. Adding schemas makes more work routine, which helps automation. It also makes the checker larger, which works against the de Bruijn criterion. One way to measure this is to plot the coverage of a set of schemas, the fraction of justification instances across many runs that the checker can decide, against the number of schemas. The shape of that curve shows how much automation each paragraph of trusted specification buys.

# Part 9. How the parts fit together

Each part answers the shared question from Part 1 for one object, and the answers fit into one structure.

The two-layer graph of Part 4 is the common representation. Its claim layer and context say what we want to know and how to read it. Its demand layer and assumptions say what was done and what it relied on. Its justifications say why the work supports the claims.

Part 2 shows how to build the demand layer from an agent's log: abstract the log by effect and data scope, slice it backward from each claim, and turn the reads that matter into context imports. Part 3 shows that the same move, keeping roots and rules and deriving the rest, gives the smallest useful representation of a topic, and that a Galois connection is the condition for moving between levels safely. Parts 5 and 6 show how to keep the trusted part small, and how a person can understand that trusted part by reading a specification instead of code. Part 7 reads the graph's state as a work list. Part 8 reads the boundary between schemas and judgments as the place where people are needed.

The four uses in Figure 2 are therefore four readings of one object. The same graph serves as a concept map when read for understanding, as a certificate when read for checking, as a work list when read for managing, and as an automation boundary when read for deciding where people are needed.

# Part 10. Applying this to Math 199

## 10.1 What the course asks for

The Math 199 contract has three parts: finish a limited set of streamflow experiments; use the hydrology workflow as a small case study for mathematical ideas in agentic systems, focused on sequential decision-making and uncertainty in model evaluation; and present the streamflow work, the mathematical methods and the preliminary agentic case study at the end of the quarter. The contract states the aim as a narrowly defined way to evaluate agentic methods in a scientific setting, rather than a general agentic framework.

The material in this guide fits that aim closely, because the two-layer graph and its checker supply such a definition. Under it, an agentic method is evaluated by whether its outputs come with certificates that a small, stated checker accepts, and by how much of its work falls inside the routine region.

## 10.2 How each thread maps onto the contract

| Contract element | Thread in this guide | Concrete product |
|---|---|---|
| Streamflow experiments | Part 4, applied to the published paper (10.3) | the paper's main claim written as a two-layer goal structure, with each justification checked from stored results |
| Sequential decision-making | Parts 7 and 8 | the orchestrator's choice of the next task from the frontier, and the routine/judgment boundary as the decision about when a person acts |
| Uncertainty in model evaluation | Parts 2 and 5 | scope checks on what data an evaluation used, tolerances set from method spread, the agreement test, and the gap between "no detectable difference" and equivalence |
| A narrow way to evaluate agentic methods | Parts 2, 5, 6 | certificate acceptance rate, checker coverage, and detection of planted faults, reported against a one-page schema specification |
| Mathematical methods | Parts 3, 5, 6 | backward slicing, Galois connections between levels, the acceptance condition and trusted base, sheaf agreement from the first GSN report |

## 10.3 Case study one: the streamflow paper as a goal structure

The question. Can the two-layer graph express a real, published scientific argument from this lab, and does writing it down this way show anything the paper's prose does not?

How it builds on existing work. The XAI4Science paper holds a standard 64-unit multi-basin LSTM and its training configuration fixed, across 183 eastern CAMELS basins, and changes only the spatial input. Its main claim is that the gain from an inferred river network comes from proximity between gauges, not the upstream connectivity the network was built to encode. The paper supports this with four findings, which become four sub-goals in Figure 10.

![Figure 10. The XAI4Science paper's main claim as a two-layer goal structure. Each sub-goal is supported by one family of runs, through a justification whose schema is named on the purple edge. Gb is only partly supported, which the structure makes visible.](figures/fig10_paper_gsn.png)

Ga: the network helps only as a daily signal. As a static descriptor of basin position it changes NSE by +0.001 and is not significant at any seed; as neighbours' previous-day discharge it adds +0.035. Gb: at matched distance, an upstream neighbour and a non-upstream basin give gains that cannot be told apart. Gc: the two nearest gauges outperform the network, +0.081 against +0.043 on the 150 connected basins. Gd: the reliable gain is below median flow, and upstream precipitation does not reproduce it. The context fixes the basins, the training, validation and test years, and the fixed model. Two assumptions are imported by the tasks that rely on them: that a 15 km minimum separation limits overlap between catchments, and that three seeds are enough to judge reproducibility.

What the structure shows. Gb is the one sub-goal whose justification does not fully pass. The paper reports that its distance-matched comparison establishes no detectable difference across 450 paired comparisons, and that an equivalence test with a ±0.01 NSE bound passes when seeds are pooled but at only one of the three seeds. In the graph this appears as a justification with an equivalence schema that is only partly met, and as an assumption (three seeds are enough) that the evidence puts under strain. The paper states this limitation in its text; the graph puts it where a reader of the argument's structure sees it immediately. Assumption A1 is likewise a stated limitation of the paper: the separation rule limits overlap geometrically rather than measuring it.

Methodology. Write the structure by hand from the paper. For each justification, store the per-basin, per-seed predictions that the paper's numbers come from, and implement the schema as a small checker that recomputes the reported difference and its test from those predictions. Add a scope check that every reported number uses the 2005 to 2008 test period and the stated basin set. Run the checker and record which justifications pass.

What results would show. If every number in the paper recomputes from stored predictions and the structure accepts except at Gb, the method has turned a paper's argument into something checkable with a handful of short checkers, and it has located the paper's weakest link mechanically. If any number fails to recompute, that is a finding about the paper.

Why it is worth doing. It applies the agentic-science machinery to the lab's own published result, which ties the streamflow and agentic halves of the course together. It needs no new training runs, only the stored outputs of runs already done.

## 10.4 Case study two: an agentic hydrology workflow with real logs

The question. When real language-model agents carry out the regime-selection task from the first GSN report, how much of their logs can be left out of checking, how often do the checks catch planted errors, and how much of the work is routine?

How it builds on existing work. The `gsn_hydro` prototype already has the hydrology goal structure, the type and agreement checks, and a backend for real model calls. Part 2 adds effect abstraction, slicing and scope checks, and Part 4 changes how assumptions and justifications attach.

Methodology. Run real model calls on the task for a set of basins and several runs per basin, with file and dataframe access logged while the agents run. Abstract each log, slice it, build the certificate, and run the checker. Plant read-scope faults (sampling, truncation, the wrong basin) in a pre-registered fraction of runs. Measure the fraction of steps left out, the agreement of automatic slices with hand-labelled slices on a sample, the fraction of justification instances the checker decides, and the detection rate for planted faults with scope checks and recomputation together versus recomputation alone. Pre-register the protocol as in the first GSN report.

What results would show. The worked example in Part 2 predicts that recomputation alone will miss scope faults whenever a sample happens to be representative, while scope checks will not. A high fraction of steps left out with accurate slices would support the claim that reads can be dropped from checking. The coverage figure gives a first point on the trade-off curve from Part 8.

Why it is worth doing. It tests the central practical claim of the notes, that most of an agent's activity does not need checking, on real agent behaviour rather than constructed logs.

## 10.5 Supporting work

Two smaller pieces support the case studies. The first is the checker test suite from Part 6: convert the faulty records from the first GSN report and the logs from Part 2 into labelled certificates, write a second independent implementation of each schema, and report how many certificates each implementation classifies correctly and whether the two ever disagree. The second is a concept map for an unfamiliar topic, following Part 3: choose a topic neither of us knows well, such as methods for recession analysis, have agents draft the map with formulas, fix roots and judgments by hand, and check that every derived node recomputes. Record the time taken and the structural errors caught.

## 10.6 A staged plan

The work divides into three stages by dependency.

The first stage builds the shared pieces: the one-page schema specification, the schema checkers in the two-layer form, run-time logging of data access, and the slicer. Everything else depends on these.

The second stage runs the two case studies. The paper case study needs only stored predictions and can start first. The agentic workflow case study needs the logging from stage one and real model calls.

The third stage collects the results into the course deliverables: the checker test suite, the coverage and detection figures, the paper's goal structure, and a short written account of what each thread contributes.

## 10.7 How it fits the paper and the presentation

The final presentation has three parts set by the contract. The streamflow experiments are presented through the paper's goal structure in Figure 10, which shows the findings and their support in one picture. The mathematical methods are backward slicing as a sound abstraction, the acceptance condition and trusted base of Part 5, and the agreement test from the first GSN report. The agentic case study is the workflow from Part 10.4, reported through the measures defined there, with Figure 2 as the summary of how one structure serves understanding, checking, managing and automating.

## 10.8 Questions for the next meeting

Is "the smallest thing I care about to evaluate alignment" the set of claims, their support and the side effects, as Part 2 assumes, or should it also include how the agent got there, for example whether it followed a stated plan?

Should assumptions attach only to tasks, or should claim-level assumptions such as "the test years were not used for model selection" stay on the claim side?

Is the "meta de Bruijn" meant for our own checker, as a specification plus independent checking of the checker, or for studying Lean as an object in its own right?

For the routine/judgment split, is the aim to minimize human involvement, or to make the remaining judgment calls as clear as possible to the person who makes them?

Should the paper case study in 10.3 be part of the course deliverable, and is the concept-map direction in scope for this quarter or background?

# Part 11. Literature review

## 11.1 Three papers to read first

1. Carneiro, "Lean4Lean: Verifying a Typechecker for Lean, in Lean", TYPES 2025 (LIPIcs vol. 384, 2026). [arXiv:2403.14064](https://arxiv.org/abs/2403.14064). Read with the online book *Type Checking in Lean 4* ([ammkrn.github.io/type_checking_in_lean4](https://ammkrn.github.io/type_checking_in_lean4/)).

    This is the most direct answer to the question of how to trust the Lean kernel without reading it. The paper presents an independent checker for Lean 4 written in Lean, fast enough to check all of Mathlib, and begins to prove that it implements an abstract statement of Lean's typing rules. Its Section 2 is a compact, readable definition of the type theory, which is the abstraction the notes ask for. Its account of a soundness bug found through the verification work shows why the link between rules and code is worth checking by machine. The companion book explains what the kernel does and lists what a user trusts when accepting a Lean proof. Together they are the model for the one-page schema specification and test suite in Part 6.

2. McConnell, Mehlhorn, Näher and Schweitzer, "Certifying Algorithms", Computer Science Review 5(2), 2011. [doi:10.1016/j.cosrev.2010.09.009](https://doi.org/10.1016/j.cosrev.2010.09.009)

    This survey develops the idea that a program should return, with each output, a witness that a simple checker can verify, so the user never has to trust the program itself. Its examples include bipartiteness with an odd cycle as the witness of failure, planarity with a Kuratowski subgraph, and maximum flow with a minimum cut, and it proves that every deterministic program can be made certifying. It is the template for agent outputs: the agent is the untrusted algorithm, the certificate of Part 4 is the witness, and each schema is a checker. Its requirement that checking be much simpler than computing is the design rule for Part 5.

3. van Zelst, Mannhardt, de Leoni and Koschmider, "Event abstraction in process mining: literature review and taxonomy", Granular Computing 6, 719–736, 2021. [doi:10.1007/s41066-020-00226-2](https://doi.org/10.1007/s41066-020-00226-2)

    Process mining has worked for years on the problem in the first lines of the notes. Logs record events at a finer grain than the activities analysts care about, and they have to be abstracted before anything useful can be learned from them. This survey organizes the existing techniques by how they abstract, for example whether they are supervised and whether they use domain knowledge. Read it with the AgentTrails preprint below, which applies a provenance-based abstraction to agent logs, to see which established techniques have not yet been tried on agents.

## 11.2 The wider literature, by theme

Small trusted checkers. Barendregt and Wiedijk, "The challenge of computer mathematics", Phil. Trans. R. Soc. A 363 (2005), where the de Bruijn criterion is named. Paulson, "The de Bruijn criterion vs the LCF architecture" (blog, 2022). Carneiro, *The Type Theory of Lean*, master's thesis, Carnegie Mellon, 2019. The Lean Language Reference, section "Validating a Lean Proof", on `#print axioms`, `lean4checker`, the `comparator` tool and the Lean Kernel Arena. Wiedijk on the de Bruijn factor.

Certificates for untrusted computation. Necula, "Proof-Carrying Code", POPL 1997. Appel, "Foundational Proof-Carrying Code", LICS 2001. McConnell et al. 2011 (above). Beyer's work on correctness witnesses for software verifiers.

Logs, provenance and slicing. Weiser, "Program Slicing", IEEE TSE 1984. Buneman, Khanna and Tan, "Why and Where: A Characterization of Data Provenance", ICDT 2001. The W3C PROV data model (2013). Wu, Castelo, Liu, Silva and Freire, "AgentTrails: Towards Trust and Reuse for Agentic Tasks", VLDB 2026 DASHSys workshop ([arXiv:2607.18816](https://arxiv.org/abs/2607.18816)). Studies of coding-agent trajectories: SWE-AGI ([arXiv:2602.09447](https://arxiv.org/abs/2602.09447)) and the code-review agent study ([arXiv:2607.16740](https://arxiv.org/abs/2607.16740)). Process mining applied to agent execution trajectories (PMAI 2025, CEUR Vol-4087).

Concept maps and levels of abstraction. Massot, `leanblueprint`, and Tao's 2023 blog post on formalizing PFR with a blueprint. Zhu, LeanArchitect ([arXiv:2601.22554](https://arxiv.org/abs/2601.22554)), which generates blueprint structure from Lean code. Spivak and Kent, "Ologs: A Categorical Framework for Knowledge Representation", PLoS ONE 7(1), 2012. Cousot and Cousot, "Abstract Interpretation", POPL 1977. Wu et al., "Autoformalization with Large Language Models", NeurIPS 2022.

Workflows and incremental re-checking. Mokhov, Mitchell and Peyton Jones, "Build Systems à la Carte", ICFP 2018, and the expanded JFP 2020 version.

Automation and routines. Parasuraman, Sheridan and Wickens, "A model for types and levels of human interaction with automation", IEEE Trans. SMC-A 30(3), 2000. Leno et al., "Robotic Process Mining: Vision and Challenges", Business & Information Systems Engineering 63(3), 2021, and "Identifying candidate routines for Robotic Process Automation from unsegmented UI logs", ICPM 2020.

From the first GSN report and still relevant. The GSN Community Standard v3; Odu et al. 2025 on language models instantiating GSN patterns; Hansen and Ghrist on discourse sheaves; Strands Labs AI Functions.

# Sources

Barendregt and Wiedijk 2005 (as cited in https://arxiv.org/pdf/2003.06458) · Paulson 2022: https://lawrencecpaulson.github.io/2022/01/05/LCF.html · Type Checking in Lean 4: https://ammkrn.github.io/type_checking_in_lean4/ · Lean4Lean: https://arxiv.org/abs/2403.14064 and https://drops.dagstuhl.de/entities/document/10.4230/LIPIcs.TYPES.2025.2 · Lean reference, Validating a Lean Proof: https://lean-lang.org/doc/reference/4.31.0/ValidatingProofs/ · Lean Kernel Arena: https://arena.lean-lang.org/ · Carneiro 2019 thesis: https://github.com/digama0/lean-type-theory/releases · Certifying algorithms: https://doi.org/10.1016/j.cosrev.2010.09.009 · Necula 1997: https://courses.grainger.illinois.edu/cs421/fa2010/papers/necula-pcc.pdf · Event abstraction survey: https://doi.org/10.1007/s41066-020-00226-2 · AgentTrails: https://arxiv.org/abs/2607.18816 · SWE-AGI: https://arxiv.org/abs/2602.09447 · Code-review agent study: https://arxiv.org/abs/2607.16740 · Process mining of agent trajectories: https://ceur-ws.org/Vol-4087/paper3-Long.pdf · Robotic process mining: https://doi.org/10.1007/s12599-020-00641-4 · Leno et al. ICPM 2020: https://minerva-access.unimelb.edu.au/server/api/core/bitstreams/daff9d36-499b-5e9b-90d4-07a9c71bed0d/content · Build Systems à la Carte: https://doi.org/10.1145/3236774 · Parasuraman et al. 2000: https://doi.org/10.1109/3468.844354 · Ologs: https://doi.org/10.1371/journal.pone.0024274 · PFR blueprint: https://teorth.github.io/pfr/blueprint/ · LeanArchitect: https://arxiv.org/abs/2601.22554 · XAI4Science paper: project file `xai4science_final.pdf`

Citations given from memory rather than checked against the originals (Weiser 1984, Buneman et al. 2001, W3C PROV, Cousot and Cousot 1977, Wu et al. 2022, Appel 2001, and the exact page of Barendregt and Wiedijk) should be confirmed before they go into anything submitted.
