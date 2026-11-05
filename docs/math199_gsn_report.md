# Executable Goal Structures for Agentic Science: Notes, Background, Literature and a First Experiment

Math 199, week of 3 November 2026

This report follows the six parts agreed in the analysis plan. Part 1 summarizes the ideas in the professor's notes that sit around the main proposal. Part 2 explains Goal Structuring Notation as it exists today. Part 3 explains the specific direction the professor is proposing, in technical detail. Part 4 is the literature review, with the three papers most worth reading first. Part 5 explains why hydrology is a good testbed and how this connects to other work on agentic systems for science. Part 6 describes the environment I built and the three experiments run on it.

The code, figures and raw results are in the accompanying `gsn_hydro` package.

---

## Part 1. The surrounding ideas in the notes

The main signal in the notes is the proposal to use a modified Goal Structuring Notation as an executable structure for coordinating agents, with agreement between agents checked by types and sheaves. Around that proposal are several other ideas. Each is summarized here in a few sentences, together with what the literature says about it.

**AI Functions and just-in-time construction.** The notes begin with a framework, recorded as "S_labs", in which a function is declared with a signature and a prompt and an LLM fills in its body at run time. This is almost certainly Strands Labs AI Functions, released by AWS in February 2026 as the `strands-ai-functions` package. A decorated Python function has a docstring that serves as the prompt and a return type that serves as the contract; post-conditions are checked after each call and failures are fed back to the model for a retry. Later versions add `ai_compile`, which asks the agent to write a program once, prove it against the contract and then run it as ordinary code, and an experimental mode where the answer is returned with a Lean proof. The README describes this as just-in-time compilation for agentic logic. The relevant point for us is that the model sits inside a typed box and the caller sees an ordinary function.

**AI as the compiler, wrapped in determinism.** The notes state that "AI is the compiler, or we wrap AI in some level of determinism", and that the AI goes into "undetermined regions" of a structure that "we hope builds more structure". This inverts the common agent design, where a model orchestrates and deterministic code is a tool it calls. In the proposed design, deterministic structure orchestrates and the model is called only inside holes. The established concepts this maps to are typed holes (Hazel, Agda, Idris), program sketching with holes (SKETCH), counterexample-guided synthesis with the model as the proposer and a checker as the verifier, and design by contract. The hope that the structure builds more structure has a concrete reading: filling a hole can produce new, smaller holes, as in top-down refinement.

**Generalization and decomposition inform each other.** The notes say that what is known, and what is known to be unknown, should shape how a problem is decomposed, and that the decomposition should in turn change what is known. This makes decomposition an iterative process that reaches a fixed point rather than a single pass. In planning, hierarchical goal networks (and the goal-task networks of Alford et al. 2016) have exactly this property: a goal stays active while it is being decomposed and is released only when the state satisfies it, so new information can change the decomposition below it.

**Message boards and many agents.** Coordination through a shared board is the blackboard architecture from classical AI (HEARSAY-II in the 1970s, BB1 in the 1980s). Contributions become persistent, inspectable entries rather than private messages, which is what makes checking them possible. The classical systems found that the hardest part was control: deciding who writes next and keeping the board from filling with junk. Recent LLM versions (MetaGPT's publish-subscribe pool, PatchBoard) rediscover this; PatchBoard reports that schema-typed writes blocked malformed entries but let through 43% of false ones. On the number of agents, the evidence is cautious. Kim et al. (2025) find that coordination stops helping once a single agent is reasonably strong and that multi-agent designs lose 39–70% on sequential tasks; independent agents amplified errors about 17 times, centralized coordination about 4 times. The MAST taxonomy attributes most multi-agent failures to specification (42%) and verification (21%) rather than model capability. "A lot of agents" is therefore better treated as a hypothesis to test than an assumption.

**Flexible representation goes with verifiable reward.** Rigid representations are easy to check and express little; flexible ones express a lot and resist checking. The notes claim the two must be designed together. In this project, a typed record with declared units and ranges, plus a sheaf saying which records make claims about the same quantity, is exactly a representation built so that agreement can be computed. For hydrology, the verifiable reward is unusually clean: any claim about a basin can be checked against its observed discharge.

**Orchestrator, reasoner, workers.** The notes propose three tiers with matched model classes: an orchestrator that chooses strategies, a strong reasoner (the notes suggest a mixture-of-experts model), and many lightweight workers at the leaves. Routing and cascades between models of different cost (FrugalGPT, RouteLLM, the `@routed` decorator in Strands) are the practical side of this. The structural point is that the goal graph says which tier a node belongs to, because a worker hole has a narrow typed contract and a strategy choice does not.

**Why not reinforcement learning.** The notes argue that RL needs clearly defined states and rewards, which open-ended science does not have, while a goal structure gives decomposition without them. The defensible version of this claim, based on the goal-and-task literature, is that hierarchical RL (options, MAXQ, feudal and goal-conditioned RL) decomposes behaviour inside a fixed decision problem, with subgoals and pseudo-rewards defined over a given state and action space. A goal structure addresses an earlier question: what counts as success, and how it breaks down, when no such interface has been fixed. The two are complementary. Abel et al. (2021) show that some natural task specifications have no Markov reward even in a fixed MDP, and Bowling et al. (2023) give the conditions under which reward-based goal specification is valid, which open-ended scientific goals have no guarantee of meeting.

**LLMs are bad at organizing these structures, so build them by hand first.** This turns out to be well documented (Part 4). Odu et al. (2025) found that GPT-4-class models instantiating GSN patterns without domain knowledge matched the ground truth in 2–5% of cases, lost the goal hierarchy, invented element types and produced 42 nodes where 24 were correct. LLMs reviewing GSN structures were least informative on well-formedness and barely agreed with one another. The instruction to fix the graph by hand is the right starting point.

---

## Part 2. Goal Structuring Notation

### 2.1 Origin and purpose

Goal Structuring Notation was developed at the University of York in the 1990s, principally in Tim Kelly's 1998 doctoral thesis, as a way of writing safety arguments. A safety case is a structured argument, backed by evidence, that a system is acceptably safe to operate in a given context. Before GSN these arguments were usually long prose documents in which it was hard to see which claims rested on which evidence. GSN draws the argument as a graph. It is now standardized by the Assurance Case Working Group of the Safety-Critical Systems Club (Community Standard v1 in 2011, v2 in 2018, v3 in 2021) and is used in avionics, rail, nuclear, automotive and medical-device certification. The Object Management Group's Structured Assurance Case Metamodel (SACM) is a parallel metamodel that GSN maps onto.

### 2.2 Elements

GSN has six core elements.

| Element | Shape | Meaning |
|---|---|---|
| Goal | rectangle | A claim, written as a proposition that can be true or false ("The LSTM improves streamflow prediction over the baseline"). |
| Strategy | parallelogram | The reasoning step that links a goal to the subgoals that support it ("Argue over each source of error"). |
| Solution | circle | A reference to evidence. It makes no claim of its own ("Per-basin NSE table"). |
| Context | rounded rectangle | Information needed to interpret a claim ("CAMELS-US, 531 basins, 1999–2008 test period"). |
| Assumption | ellipse marked A | A statement deliberately left unsupported ("Test years were not used for model selection"). |
| Justification | ellipse marked J | The rationale for a goal or strategy. |

Two relationships join them. SupportedBy (solid arrowhead) is an inferential or evidential link. The standard permits only four forms: goal to goal, goal to strategy, goal to solution, and strategy to goal. A strategy cannot point directly at a solution; it must point at goals, which point at evidence. InContextOf (hollow arrowhead) runs from a goal or strategy to a context, assumption or justification.

### 2.3 How a goal structure is read

Figure 1 is a small standard goal structure for a research claim of the kind our lab makes.

![Figure 1](gsn_hydro/results/figures/fig1_standard_gsn.png)

*Figure 1. A goal structure in standard GSN. G1 is supported through strategy S1 by two subgoals. G2 is supported directly by evidence. G3 is supported through a second strategy whose subgoal G5 is undeveloped (the diamond).*

The structure is read top-down. G1 is the claim. It is interpreted in the context C1 and C2, which fix the data and what "improves" means. Strategy S1 says how G1 will be argued: by showing that the gain exists (G2) and that it is not an artifact of the evaluation (G3). The justification J1 explains why both are needed. G2 is supported directly by a solution. G3 carries an assumption, A1, and is argued through a second strategy over each known source of artifact. G4 is supported by an audit; G5 is marked undeveloped, meaning this part of the argument has not been worked out.

Several rules govern what this means.

SupportedBy is conjunctive. The subgoals of a strategy jointly establish the parent. If two strategies hang from the same goal, the standard reads that as both lines of argument being required. There is no built-in way to say "either of these strategies would do". Alternatives exist only in the pattern extension, as a Choice that must be resolved before the argument is finished. This matters for the professor's experiment, where seasonal and flashy are competing strategies.

Context and assumptions are inherited downward. Context attached to a goal applies to every subgoal below it, and the argument below must not contradict it. An assumption attached to a goal or strategy covers the whole argument beneath it. A justification applies only to the element it is attached to.

Undeveloped elements are placeholders. A hollow diamond on a goal or strategy says that part of the argument is still to be built. In the formal treatments below, an undeveloped goal is literally a hole in a program.

### 2.4 Extensions

The standard defines four extensions. The pattern extension adds multiplicity ("one goal per hazard"), optionality, Choice ("m of n") and parameters written as `{X}`, so that a reusable argument template can be instantiated from a table of data. The modular extension splits a large argument into modules that reference each other through away goals, away contexts and contracts, with v3 adding formally defined module interfaces. The confidence extension (v3) adds assurance claim points, which can be placed on evidence and also on relationships, so that a separate argument can be made about whether a particular inference step is sound. The dialectic extension (v3) adds a Challenge relationship and decorators for defeated elements, so that counter-arguments can be recorded.

### 2.5 Formal treatments

GSN as published is a notation, not a logic, and several groups have given it formal semantics. Denney and Pai (2013) define an argument structure as a finite rooted DAG with typed nodes and well-formedness rules, and give patterns a semantics as the set of structures reachable by instantiation. Takeyama and colleagues wrote assurance cases in Agda, where a goal is a type, a strategy is a function from proofs of subgoals to a proof of the parent, evidence is a term and an undeveloped goal is an Agda hole. PLACIDUS (Murphy et al. 2024) does the same in Lean, checking that the conjunction of children implies the parent. Isabelle/SACM (Foster et al. 2021) is a type-checked document rather than a proof term. Bloomfield and Rushby's Assurance 2.0 reads a finished case as a proof whose reasoning steps must be indefeasible and whose evidence steps are weighed, and SEI's eliminative argumentation builds confidence by recording and eliminating defeaters.

The Agda reading is worth keeping in mind for Part 3: an undeveloped goal in a typed assurance case is a typed hole, which is exactly what an AI function is.

### 2.6 Dynamic assurance cases

Assurance cases are normally written once and reviewed. A smaller line of work keeps them alive during operation. Denney, Pai and Habli (2015) proposed dynamic safety cases updated through a system's life. ENTRUST (Calinescu et al. 2018) builds a partial goal structure at design time with placeholders for requirements that can only be checked at run time, and fills them with the results of run-time verification; the same results drive reconfiguration. ACCESS (Wei et al. 2024) evaluates a model-based case every 50 ms in an underwater-vehicle prototype. In all of these the case records why a decision was made. None of them uses the case itself as the structure that dispatches work and chooses between strategies, which is what the professor proposes.

---

## Part 3. The professor's direction

### 3.1 The proposal in one paragraph

Write the scientific task as a goal structure by hand. Leave holes where content is needed and fill them with AI functions, so that every model output arrives in a typed slot. Coordinate the agents that fill the holes through a shared board. Check what they produce in two stages: first that each output fits its slot (a type check), then that outputs which make claims about the same thing agree with each other (a sheaf condition). Wire the solution nodes back to an orchestrator so that arriving evidence changes which strategy is pursued. The goal structure is then both the argument for the result and the program that produces it.

The rest of this part goes through each piece as I implemented it, what the literature already has, and what is new.

### 3.2 Task nodes

The notes distinguish goals, which "have a very particular structure", from tasks, which are "something we want to see happen". The literature on goals and tasks supports a precise version of this.

A goal is a proposition. It is true or false of a state of affairs, says nothing about how it is achieved, can be achieved in several ways, and remains in force until the evidence shows it holds. A task is an action. It has an executor, preconditions, effects, a completion condition and a failure condition, it commits to one way of doing something, and it is used up when it is run. In goal-task networks (Alford et al. 2016) the two differ in their discharge semantics: a goal is released only when the state satisfies it, while a task is released by being executed or decomposed.

The consequence for GSN is that finishing a task does not establish a goal. Writing Done(τ) for "task τ completed" and Eff(τ) for its intended effect, Done(τ) does not entail G; an explicit warrant Done(τ) ∧ Eff(τ) ∧ Context ⊢ G must be argued. In the implementation this warrant is the task's acceptance function: the task runs, produces a record, the record is type-checked, and the acceptance function decides whether the record supports the goal above it. A task can therefore complete and still leave its goal refuted, as when a model fits but its validation NSE is below threshold.

Tasks also have failure modes goals do not: they can time out, crash, be inapplicable because a precondition fails, report completion falsely, or complete correctly while the goal stays unmet. All of these show up in the experiments in Part 6.

Concretely, a Task node in `gsn.py` carries the context keys it needs (`inputs`), a function to run (an AI function or a deterministic verifier), an output type, an acceptance function, and an `exports` map naming which fields of a verified result become context for later tasks. Each run produces a Solution node holding the record. Standard GSN has no Task; SACM has Activity and Event elements but these record the provenance of evidence, not demands. Goal-oriented requirements frameworks (KAOS, i*, Tropos) do have the distinction, and GSN partly grew out of KAOS, so the modification is new for GSN without being new as a concept.

### 3.3 Context as import

The notes say context "fits the goal as an import on other goals". GSN already scopes context downward, so the new part is making the scope operational and explicit for agents that read it.

In the implementation, each node's visible context is the union of the bindings of every context node attached to it or to any of its ancestors. A task can read only the keys in its visible context. When a task's result is accepted, its exported fields are added as a context binding on the nearest enclosing strategy, so they become visible to the rest of that strategy and nowhere else. The verified annual period found under the seasonal strategy is visible to the seasonal fit and invisible to the flashy fit. When the orchestrator later adds a hybrid strategy, it attaches a context node that explicitly imports the verified period from the seasonal branch and the verified recession timescale from the flashy branch. Reusing a result across strategies requires a visible import, which is the namespace discipline the notes ask for. GSN's modular extension (away goals, module interfaces, contracts) is the closest existing analogue.

### 3.4 Assumptions on tasks and justifications as edges

In standard GSN a justification is a node attached to one element, and an assumption is a node attached to a goal or strategy. The professor proposes that assumptions can attach to tasks and that justifications become edges of a bipartite graph between assumptions and the goals, strategies and tasks they license.

I implemented a justification as a triple (assumption, target, warrant). The assumption node can name a checker goal, the subgoal whose evidence decides whether the assumption holds. This gives the edge an operational meaning. If the checker goal is refuted, the assumption is refuted, and every node in the subtree of every target it licenses is marked invalidated, except the checker's own subtree, which keeps its verdict.

The point of the distinction between refuted and invalidated is that it separates two different reasons for rejecting a line of argument. Refuted means the evidence counts against the claim. Invalidated means the claim was never appropriate to make, because something it rested on is false. A flashy model can fit a seasonal basin with acceptable NSE; in standard GSN that would support the fit goal. With justification edges, the fit is invalidated because the flashy assumption was refuted, whatever its score. This is the main thing the bipartite edges buy: an assumption and everything that depends on it become a unit that can be withdrawn together.

The closest prior work is SACM, where relationships are first-class assertions that can be argued about, and GSN v3, which allows assurance claim points and challenges on relationships. Making justification only an edge, and bipartite between assumptions and the claims or tasks they license, appears to be a genuinely new re-typing.

### 3.5 Choice between strategies

Because SupportedBy is conjunctive, standard GSN cannot express "the regime goal is supported by whichever of these strategies works". I added a `choice_k` attribute on a goal: a goal with `choice_k = 1` is supported when at least one of its strategies is supported, refuted when all are refuted, and undecided otherwise. When several strategies are supported, the orchestrator picks the one whose fit has the best validation skill and records the decision on the board. This is the minimal disjunctive semantics the experiment needs. Trusta's AND/OR edges and Dempster–Shafer treatments of redundant premises are the precedents.

### 3.6 Solution feedback and the orchestrator

The orchestrator in `orchestrator.py` is a blackboard controller, written as ordinary deterministic code. On each step it finds the runnable tasks: pending tasks whose inputs are in scope and none of whose licensing assumptions (on the task or any ancestor) is refuted. It runs the first in a fixed priority order, posts the result to the board, sets the solution status from the acceptance function, propagates statuses through the graph, and promotes verified exports into scope. When nothing is runnable and the choice goal is not supported, it may extend the structure; at present the only extension is the hybrid strategy described above, added by a fixed rule, with a well-formedness check before and after. Then it decides.

This is where the proposal departs from dynamic assurance cases. In ENTRUST the case is filled in by run-time results. Here the case decides what runs: a refuted assumption removes every task under it from the runnable set, and an unsupported choice goal triggers structural extension. The structure "builds more structure" only in this limited, rule-based sense. Letting a model propose the extension is the obvious next step and also the riskiest, given the evidence in Part 4.

### 3.7 Agreement: types, then sheaves

The notes say there is a "type-theoretic way of asserting agreements" and a "sheaf-theoretic way", and that "sheaf theory implies some restriction". These are two levels, and the second only says something the first does not when the structure has the right shape.

**The type level.** Each hole declares an output type (`types.py`): named fields with base types, ranges, units, and refinement predicates that relate fields within one record. For example, the water-balance hole must return mean discharge q̄, mean precipitation p̄ and runoff ratio ρ with the refinement q̄ = ρ·p̄. A type check is local: it looks at one output and the slot it is going into. It catches malformed output, missing fields, values out of range, unit mistakes and internally inconsistent records. It cannot see whether two well-typed records agree with each other.

**The sheaf level.** Let the contributions be the vertices of a graph. Contribution v reports a vector x_v in its stalk F(v) = ℝ^{d_v} (the numeric claims it makes). An edge e = (u, v) joins two contributions that make claims about a common quantity, with stalk F(e) and restriction maps F_{u⊴e}: F(u) → F(e) and F_{v⊴e}: F(v) → F(e) that express each side's claim in the shared terms. Here the maps are coordinate projections (each picks out the shared quantity), but in general they can convert units, aggregate, or express one quantity through others. The coboundary δ: C⁰ → C¹ is

  (δx)_e = F_{v⊴e} x_v − F_{u⊴e} x_u,

and the global sections are H⁰ = ker δ, the assignments on which every pair of overlapping contributions agrees. Agreement among all contributions is the statement x ∈ H⁰. The sheaf Laplacian L = δᵀδ has the same kernel, and its heat flow converges to the projection of x onto H⁰ (Hansen and Ghrist 2019), which is a way of fusing contributions into the nearest consistent assignment.

Real contributions never agree exactly, because two correct implementations make slightly different reasonable choices. So the useful question is statistical: are the reports consistent with noisy observations of one global section? Suppose x = x* + ε with x* ∈ ker δ and ε ~ N(0, Σ). Then

  T(x) = min_{y ∈ ker δ} (x − y)ᵀ Σ⁻¹ (x − y) = (δx)ᵀ (δ Σ δᵀ)⁺ (δx) ~ χ²_r,  r = rank δ = dim C⁰ − dim H⁰.

This is a generalized least squares goodness-of-fit test with δ as the condition matrix. The sheaf-theory sources I found do not state it, although it is standard in geodetic network adjustment (Baarda's global test), in fault detection, and in loop-closure checks in SLAM. The minimizer y is the GLS estimate of the global section, and the contribution whose removal reduces T the most is the most likely culprit, which is the statistical counterpart of Robinson's consistency filtration and of Baarda's data snooping. All of this is in `sheaf.py`, and a unit test confirms that T follows χ²_r under the null.

**When the sheaf condition says more than pairwise checks.** If every contribution reports its full state and the graph is a tree, agreement on each edge is the same thing as being a global section; H¹ = coker δ is zero and nothing is gained over checking edges one at a time. Nontrivial obstructions need cycles in the overlap structure, and these arise in three ways: several independent versions of the same hole (redundancy), the same accepted result used as an anchor by several holes (shared evidence), and contributions that report partial, overlapping views of several quantities. The last is the setting of Abramsky's work on contextuality, where every pair of views agrees but no single assignment is consistent with all of them. In the implementation, the determinism wrapper creates cycles deliberately by requesting k versions of each hole and gluing them with already accepted anchors.

**What "implies some restriction" can mean.** In the internal logic of a sheaf topos, an existence statement can hold locally, on each piece of a cover, without there being a global element that witnesses it. A collection of contributions can each be well-typed, so each slot is locally filled, and still fail to glue. The sheaf condition is the additional restriction that well-typed local pieces amalgamate uniquely. That is the precise sense in which the sheaf level adds to the type level.

**A warning from the agreement literature.** Hansen and Ghrist's discourse sheaves model agents with private opinions and public expressions, and their "learning to lie" result shows that if agents can adapt their own restriction maps (how they report), they can reach apparent consensus without changing what they hold. For LLM agents that choose how to phrase or summarize their output, this is the main failure to design against. In the implementation the restriction maps are fixed by the output types and are never chosen by an agent.

**What the sheaf is over.** The plan listed this as an open question. In the implementation the base space is the overlap graph of contributions: vertices are hole outputs (versions and anchors), edges are shared quantity tags. This is different from putting a sheaf over the goal graph itself, which is the other natural choice and would be needed to say something about whether an argument as a whole is coherent. I found no prior paper that defines a sheaf over an assurance case or argument structure, so either choice is new.

### 3.8 The determinism wrapper

The wrapper (`Determinism` in `agents.py`) is the concrete form of "wrap AI in determinism". For each hole call it requests up to k versions from the backend, discards any that fail the type check, builds the overlap sheaf of the surviving versions together with the accepted anchors, and runs the gluing test at α = 10⁻³. If the test passes, it returns the record taken from the fused global section. If it fails, it drops the version the localization blames and requests a replacement, until the call budget is spent, in which case it abstains. Abstention is a first-class outcome: the task's solution is marked undecided rather than accepting a value no check could vouch for.

The tolerances Σ are not free parameters. For each quantity, they were set from the spread of that quantity across the valid method variants of the hole on development basins (different Lyne–Hollick filter parameters, different recession-segment rules, different period grids). A disagreement smaller than the spread between correct implementations is not evidence of an error.

### 3.9 Questions to bring to the professor

Whether a task can be refuted, or only completed or failed, with refutation reserved for the goal it serves. The implementation does the second.

Whether the sheaf should be over the goal graph, over the overlap of contributions (as implemented), or over the data domain, for example basins in a river network.

Whether "builds more structure" is meant to be done by a model, and if so what it is allowed to add: new strategies, new subgoals, new assumptions, or new types.

Whether the target for the quarter is the formal notation, the working system, or a measurement of how well models build these structures.

Whether "a lot of agents" is an assumption of the architecture or a hypothesis to test.

---

## Part 4. Literature review

### 4.1 The three papers to read first

**1. Goal Structuring Notation Community Standard, Version 3 (Assurance Case Working Group, 2021), with Version 1 (2011) as the freely available companion.** [v3 record](https://scsc.uk/resources/citation_r1386.html) · [v1 PDF (FAA mirror)](https://www.faa.gov/about/office_org/headquarters_offices/ang/redac/redac-sas-201503-gsn-community-standard-v1.pdf)

This is the normative definition of the notation, and every modification the professor proposes is a change to something defined here. It gives the six elements and their meanings, the permitted SupportedBy and InContextOf connections, and the scope rules: context and assumptions apply to the whole argument below them, justifications apply only to the element they annotate, and multiple SupportedBy links are jointly required. It defines the pattern extension (multiplicity, optionality, Choice, parameters), the modular extension (away goals, contracts, and in v3 formal module interfaces), and, new in v3, the confidence extension with assurance claim points on relationships and the dialectic extension with challenges and defeated elements. Part 0 of v3 makes the point that a well-formed diagram does not make an argument good. Reading the scope and connection rules closely is the fastest way to see which of the professor's changes are already latent in the standard (context as import is close to existing scoping; tasks and bipartite justification edges are not) and where the real semantic gap is (there is no disjunctive support outside patterns). Kelly and Weaver's 2004 workshop paper, "The Goal Structuring Notation – A Safety Argument Notation", is the short tutorial version and the likely "GSN paper" the professor had in mind.

**2. Odu, Belle, Wang, Kpodjedo, Lethbridge and Hemmati, "Automatic Instantiation of Assurance Cases from Patterns Using Large Language Models", Journal of Systems and Software 222 (2025).** [arXiv:2410.05488](https://arxiv.org/html/2410.05488v1)

This is the most careful measurement of the professor's remark that LLMs are bad at organizing these structures. GPT-4o and GPT-4 Turbo were asked to instantiate formalized GSN patterns for five systems under nine settings of how much domain knowledge was supplied, five runs each, scored by fuzzy exact match, BLEU and cosine similarity against ground truth and by two human raters. Without domain knowledge, exact match was 0.02–0.05. With knowledge it reached 0.74–0.85 on one system and stayed at 0.10–0.28 on another. The paper's error analysis is what makes it useful to us: models produced flat lists instead of hierarchies, used one symbol for both strategy and solution, invented element types, omitted identifiers or duplicated them, got multiplicities wrong, left pattern decorators in finished arguments, and over-generated (42 nodes against 24). These are precisely the errors a formal well-formedness checker catches mechanically, and the paper does not use one. A companion paper (Yu et al. 2025, "LLMs as Judges", [arXiv:2511.02203](https://arxiv.org/html/2511.02203v1)) found that when LLMs review GSN cases, their reviews of well-formedness were the least informative of four criteria and inter-model agreement was near zero. Graydon and Lehman's 2025 NASA review of fourteen such studies concludes that efficacy has not been demonstrated and that none applies a formal checker. Together these support starting from a hand-built structure and give a concrete gap a Math 199 project could fill.

**3. Hansen and Ghrist, "Opinion Dynamics on Discourse Sheaves", SIAM Journal on Applied Mathematics (2021).** [arXiv:2005.12798](https://arxiv.org/abs/2005.12798)

This is the closest existing mathematical model of the agreement question. Agents are vertices of a graph, each with a private opinion space; each communication channel has a discourse space; restriction maps say how an agent expresses its private opinion on that channel, which may be selective, translated or dishonest. Two agents appear to agree on a channel when their expressions coincide, and global consensus is a global section, an element of H⁰ = ker L. The paper proves that Laplacian diffusion converges to the projection onto H⁰, characterizes the equilibria with stubborn agents as harmonic extensions, gives controllability conditions in terms of relative cohomology, and proves the "learning to lie" theorem: if opinions are held fixed and only the restriction maps evolve, the system converges to the nearest sheaf for which the current opinions are already a global section. That is apparent agreement without any change in what agents hold, and it is the reason the restriction maps in our system are fixed by types rather than chosen by agents. To get the computational foundations, read it alongside Hansen and Ghrist's "Toward a Spectral Theory of Cellular Sheaves" (2019). For the quantitative measure of disagreement, read Robinson's work on the consistency radius.

### 4.2 The wider literature, by theme

**GSN, assurance cases and their formal semantics.** Kelly's thesis (1998) and the pattern papers with McDermid (1997, 1998) established the notation and its reusable patterns. Denney and Pai, "A Formal Basis for Safety Case Patterns" (SAFECOMP 2013), give argument structures as typed rooted DAGs with well-formedness conditions, and patterns as sets of reachable instantiations. Takeyama's "Programming Assurance Cases in Agda" (ICFP 2011) and Takeyama and Kinoshita's "Assurance Case as a Proof in a Theory" (SSS 2012) treat a case as a theory plus a proof, with undeveloped goals as holes. Murphy et al., PLACIDUS ([arXiv:2407.10345](https://arxiv.org/pdf/2407.10345)), check in Lean that children imply parent. Foster et al. integrate formal proof into SACM cases in Isabelle (Formal Aspects of Computing 2021). Bloomfield and Rushby's Assurance 2.0 ([arXiv:2004.10474](https://arxiv.org/abs/2004.10474), [arXiv:2205.04522](https://arxiv.org/abs/2205.04522)) and Goodenough, Weinstock and Klein's eliminative argumentation (SEI 2015) are the main accounts of what makes an argument convincing. Wei et al.'s summary of SACM ([arXiv:1905.02427](https://arxiv.org/pdf/1905.02427)) explains why relationships there are first-class. Graydon and Holloway (Safety Science 2017) built counterexamples against nine of twelve proposals for putting numbers on confidence, which is a caution for any scoring scheme we add.

**Dynamic and executable assurance.** Denney, Pai and Habli, "Dynamic Safety Cases for Through-Life Safety Assurance" (ICSE 2015). Calinescu et al., "Engineering Trustworthy Self-Adaptive Software with Dynamic Assurance Cases" (IEEE TSE 2018), the ENTRUST methodology. Wei et al., ACCESS ([arXiv:2403.15236](https://arxiv.org/pdf/2403.15236)). These are the precedents for wiring solutions back to a controller; none uses the case as the dispatcher.

**LLMs and assurance cases.** Sivakumar et al. on GPT-4 safety case generation ([arXiv:2312.05696](https://arxiv.org/html/2312.05696v1)); Odu et al. (above) and their SmartGSN tool ([arXiv:2410.16675](https://arxiv.org/html/2410.16675v1)); Chen, Deng and Du, Trusta ([arXiv:2309.12941](https://arxiv.org/pdf/2309.12941)), which drafts subgoals with LLMs and checks constraints with Prolog and Z3; Yu et al., LLMs as Judges ([arXiv:2511.02203](https://arxiv.org/html/2511.02203v1)); Gohar et al., CoDefeater ([arXiv:2407.13717](https://arxiv.org/html/2407.13717v2)), where LLMs found most known defeaters but missed those challenging implicit assumptions; Graydon and Lehman's NASA review ([NTRS 20250001849](https://ntrs.nasa.gov/citations/20250001849)). The pattern across these is that models are useful for content and for proposing defeaters and poor at structure.

**Goals, tasks and argumentation.** van Lamsweerde's KAOS and Yu's i* are the requirements frameworks with a goal and task distinction; Alford et al., "Hierarchical Planning: Relating Task and Goal Decomposition with Task Sharing" (IJCAI 2016), give the discharge semantics; Winikoff et al. (2002) and van Riemsdijk et al. on goal types in agent programming establish that completing a task does not achieve a goal. Toulmin's claim-grounds-warrant model, Dung's abstract argumentation and ASPIC+ are the formal background against which GSN can be read. Abel et al., "On the Expressivity of Markov Reward" (NeurIPS 2021), and Bowling et al., "Settling the Reward Hypothesis" (ICML 2023), support the RL contrast.

**Applied sheaf theory.** Curry's thesis (2014) and Hansen and Ghrist's spectral theory paper (2019) give cellular sheaves and their Laplacians. Robinson's "Sheaves Are the Canonical Data Structure for Sensor Integration" (Information Fusion 2017) and his work on the consistency radius give the quantitative view of disagreement among sources. Hansen and Ghrist on discourse sheaves (above), and Bosca and Ghrist on selective adaptation ([arXiv:2601.22431](https://arxiv.org/abs/2601.22431)), model agents. Ghrist and Riess on the Tarski Laplacian handle lattice-valued (logical) stalks. Gebhart, Hansen and Schrater's knowledge sheaves type the stalks by a schema. Abramsky and Brandenburger ([arXiv:1102.0264](https://arxiv.org/abs/1102.0264)) and Abramsky et al. on cohomology and paradox ([arXiv:1502.03097](https://arxiv.org/abs/1502.03097)) give the canonical examples of local consistency without global consistency. Bodnar et al.'s neural sheaf diffusion, already in the project folder, is the learning-side use of the same Laplacian.

**AI functions, typed holes and blackboards.** Strands Labs AI Functions ([blog](https://strandsagents.com/blog/introducing-strands-labs/), [PyPI](https://pypi.org/project/strands-ai-functions/)). Blinn et al., "Statically Contextualizing Large Language Models with Typed Holes" (OOPSLA 2024). Mündler et al. on type-constrained decoding. Solar-Lezama's SKETCH. Erman et al. on HEARSAY-II (1980), Hayes-Roth's BB1 (1985) and Nii's survey of blackboard systems (1986). MetaGPT and Magentic-One for LLM-era orchestration; Cemri et al.'s MAST taxonomy of multi-agent failures; Kim et al. (2025) on when more agents stop helping.

**Hydrologic signatures and model selection.** Baker et al. (2004) on the Richards–Baker flashiness index; Ladson et al. (2013) on the standard Lyne–Hollick baseflow filter; Addor et al. (2017) on the CAMELS attributes; Sawicz et al. (2011) and Jehn et al. (2020) on signature-based classification; Stoelzle et al. (2013) on how much recession characteristics depend on method; Jakeman and Hornberger (1993) on the IHACRES loss module used in our flashy model; Clark, Kavetski and Fenicia (2011) on multiple working hypotheses in hydrological modelling; Gupta, Wagener and Liu (2008) on diagnostic evaluation; Euser et al. (2013), "A Framework to Assess the Realism of Model Structures Using Hydrological Signatures", whose notion of consistency is the template for our verifier.

---

## Part 5. Hydrology as a testbed, and the connection to agentic science

### 5.1 Why hydrology suits this architecture

The seasonal-versus-flashy choice is a real scientific decision with an existing methodology behind it. Clark, Kavetski and Fenicia (2011) argue that a hydrological model is a set of coupled hypotheses about which stores and processes matter, and that these hypotheses should be tested against each other rather than assumed. Seasonal and flashy are two such hypotheses. Each predicts a signature profile in advance: a seasonal basin should show a strong annual harmonic, high baseflow index and slow recession; a flashy basin should show a high Richards–Baker index, low baseflow index and fast recession. Verifying the assumption before fitting is Gupta's diagnostic logic and Beven's limits of acceptability. Checking that the fitted model reproduces the signatures that justified it is Euser's consistency criterion. The professor's goal structure is these practices written as a graph.

Hydrology also supplies what the notes call a verifiable reward. Every claim in the structure is about one basin's observed record, so every claim can be recomputed. Some claims overlap: the mean level of the fitted harmonic and the mean discharge from the water balance are claims about the same quantity, as are the baseflow index measured from the data and the baseflow index of a fitted model's simulation. These overlaps are where the sheaf has edges.

The domain is also honest about ambiguity. Many real basins are neither clearly seasonal nor clearly flashy; signatures are correlated; signature values depend on method choices (Stoelzle et al. found recession characteristics varying over two orders of magnitude across methods). An architecture that only works when the answer is obvious will be exposed quickly, and the mixed basins are where the hybrid extension and the "both, neither, or not identifiable" outcomes matter.

Finally, there is a clean path from synthetic to real data. A conceptual generator with known structure gives ground-truth labels for the regime, and CAMELS-US gives 671 real basins with published attributes for comparison.

### 5.2 Connection to our lab's work

Our previous work in the lab was on neural models of streamflow over river networks. Two connections are direct. First, claims of the form "the topology-aware model improves on the independent-basin model" are exactly the kind of claim a goal structure is for: the gain, the threats to its validity, and the assumptions under which the comparison is fair (as in Figure 1). Second, a river network is itself a natural base space for a sheaf. Basins are vertices, upstream-downstream links are edges, and conservation of water gives restriction maps that are not identities: the flow at a downstream gauge, minus local inflow, should match the sum of upstream contributions after routing. A river network is a tree, so on its own its H¹ is trivial, but once several sources report on the same basins (gauges, model simulations, reanalysis), the overlap structure has cycles and the gluing test has something to detect. This would be a natural second testbed after the single-basin experiment.

### 5.3 Connection to agentic systems for science

The earlier literature review surveyed systems such as the AI Scientist, the AI co-scientist, Coscientist, Kosmos and, in earth science, HydroAgent, Zephyrus and TerraBench. Two findings from that review are relevant here. Evaluations of these systems repeatedly find that the weak point is not producing an output but verifying it: an independent evaluation of the AI Scientist (Beel, Kan and Baumgart 2025) found thinly sourced manuscripts with hallucinated numbers, and the verification-gap survey (Ding et al. 2026) frames the field's main open problem the same way. POPPER (Huang et al., ICML 2025) is the closest system to what we are doing: it organizes agentic hypothesis testing around sequential falsification and keeps the Type-I error below its nominal level where most baselines did not. The professor's architecture addresses the same gap from the structural side. Where POPPER controls the statistics of a sequence of tests, a goal structure records what each test is for, which assumptions it rests on, and what has to be withdrawn when one fails. The two are complementary, and the statistical directions discussed earlier in the quarter (valid inference under adaptive testing) would naturally populate the solution nodes of a goal structure.

---

## Part 6. The environment and the first experiments

### 6.1 What was built

The `gsn_hydro` package is a small Python environment (numpy, pandas, scipy; Graphviz for figures) that implements the professor's experiment end to end. Its pieces map one to one onto the ideas in Parts 2 and 3.

`gsn.py` implements GSN in two modes. Standard mode enforces the community-standard elements and permitted links and refuses anything else at construction time. Extended mode adds Task nodes, a Produces link from tasks to solutions, context scoping as imports, `choice_k` goals, justification edges from assumptions to goals, strategies and tasks, and status propagation in which a refuted assumption invalidates everything it licenses. `lint.py` reads a goal structure from JSON and reports every structural violation by category, using the error types Odu et al. observed in LLM output. `types.py` declares the record type of each hole. `sheaf.py` implements cellular sheaves on a graph with the coboundary, H⁰ and H¹ dimensions, consistency radius, the χ² gluing test, the nearest global section and leave-one-out localization. `agents.py` implements `@ai_function` holes, the backends that fill them, and the determinism wrapper. `blackboard.py` is the message board. `orchestrator.py` builds the hydrology goal structure by hand, as the professor asked, and runs it.

The hydrology side has a synthetic basin generator (an HBV-like model with snow, soil moisture and fast and slow stores, whose structure differs from every model the strategies fit), a CAMELS loader, the signatures (Richards–Baker index; Lyne–Hollick baseflow index implemented exactly as Ladson et al. 2013, which reproduces the published CAMELS values to within 0.03 on the four test basins; recession timescale; harmonic seasonality) and three minimal models, one per strategy.

Figure 2 shows the structure before execution.

![Figure 2](gsn_hydro/results/figures/fig2_hydro_gsn_template.png)

*Figure 2. The hydrology goal structure in extended notation. Hexagons are tasks. Red edges are justifications: assumption A1 licenses the seasonal strategy S1 and the seasonal fit T12; A2 licenses S2 and T22. Blue dotted edges show which goal checks each assumption. G2 is a choice goal.*

The top goal G0 is that discharge at the basin is adequately modelled. It needs the water balance to be characterized (G1) and a regime-appropriate model to be adequate (G2). G2 is a choice among strategies. Under the seasonal strategy S1, the assumption A1 (an annual cycle dominates) is checked by G11 through task T11, which estimates the strength, period and phase of the annual cycle. If A1 holds, the verified period is promoted into S1's scope and T12 fits a seasonal model at that period. T13 then checks that the fitted model reproduces the signatures that justified it. The flashy strategy S2 mirrors this with flashiness, baseflow index and recession timescale. If neither strategy is supported, the orchestrator adds a hybrid strategy S3 whose context explicitly imports the period from S1 and the recession timescale from S2, checks both signals against relaxed thresholds, and fits a model with an annual baseline and storm response.

A run on one mixed basin produces this board (abbreviated):

```
T1   result  {q_mean: 1.744, p_mean: 3.359, runoff_ratio: 0.519}          -> supported
T11  result  {seasonal_strength: 0.109, period_days: 365, ...}            -> refuted (A1 fails)
T21  result  {rb_index: 0.384, bfi: 0.458, recession_k: 10.8}             -> refuted (A2 fails)
orchestrator structure  G2: added S3 hybrid strategy (imports S1 and S2 results)
T31  result  both signals present at 0.4 of the single-regime thresholds  -> supported
T32  result  {nse_val: 0.699, sim_bfi: 0.444, sim_rb_index: 0.436, ...}   -> supported
T33  result  {max_disagreement: 0.361, worst_edge: rb_index}              -> supported
orchestrator decision   G2: chosen S3
```

![Figure 3](gsn_hydro/results/figures/fig3_hydro_run_mixed.png)

*Figure 3. The same structure after execution on that basin. Green is supported, red refuted, grey invalidated. Both single-regime assumptions were refuted, so everything they licensed was invalidated rather than evaluated, and the orchestrator extended the structure with S3.*

### 6.2 Protocol

The protocol was fixed before any test run and is written out in `experiments/PREREGISTRATION.md`. Development used seeds 0–49 for each of the three archetypes; every design change, bug fix and threshold choice was made on those. Tests used seeds 1000–1099, run once with frozen settings. Thresholds were chosen by a 32-point grid on development seeds in which every value had a stated reason; the selected setting reached 0.90 accuracy on development data. Wrapper tolerances were set from the spread of each quantity across the valid method variants of its hole on development basins.

Two development findings are worth recording because the system's own verifier produced them. The first consistency check compared every simulated signature against every measured one and rejected seasonal models for failing to be flashy; it now checks each strategy only on the signatures its assumption commits it to. More interestingly, the first flashy model had acceptable NSE on development basins but reproduced a baseflow index of 0.08–0.12 against a measured 0.18–0.25. Its intercept had gone negative to mimic evaporative losses, which clipped low flows to zero. NSE did not notice this and the consistency goal did. The model was given an IHACRES-style wetness-index loss module, which fixed it. This is a small, concrete instance of Gupta's and Euser's argument that aggregate skill scores hide structural errors, caught inside an automated loop.

### 6.3 Experiment 1: does the structure choose the right strategy?

Each of 300 test basins (100 per archetype) was run under four conditions: the full goal structure; the structure without the consistency goals; the structure without the hybrid extension; and an unstructured baseline that fits all three models and keeps the one with the best validation NSE, which is what an agent that "tries everything" would do.

| Condition | Seasonal | Flashy | Mixed | Overall |
|---|---|---|---|---|
| Full goal structure | 1.00 | 0.79 | 0.84 | 0.88 |
| Without consistency goals | 1.00 | 0.95 | 0.84 | 0.93 |
| Without hybrid extension | 1.00 | 0.79 | 0.00 | 0.60 |
| Best validation NSE, no structure | 0.02 | 0.23 | 1.00 | 0.42 |

*Fraction of basins where the chosen strategy matches the generating archetype.*

The unstructured baseline picks the hybrid model for 98 of 100 seasonal basins and 77 of 100 flashy basins, because the most flexible model wins on score whatever the regime. Its validation NSE is slightly higher on seasonal basins (median 0.93 against 0.82 for the structure's choice) and essentially the same elsewhere. The structure gives up a little skill in exchange for a model whose form is justified by evidence about the basin, which is the trade the professor's design is meant to make.

The verifier result went the opposite way from the pre-registered hypothesis. Removing the consistency goals raised accuracy from 0.79 to 0.95 on flashy basins. Looking at the 21 flashy basins where the full structure chose nothing, 16 failed only the consistency goal: the flashy model fit well (validation NSE 0.84–0.89 in the cases I inspected) but its simulated baseflow index missed the measured one by more than the tolerance, in both directions (for example 0.12 against 0.24, and 0.29 against 0.20). The other 5 failed the flashy assumption itself. So the verifier is doing what it was designed to do: the top goal claims the discharge is adequately modelled, and for those basins the model does not reproduce the baseflow fraction. Whether this counts as an error depends on which claim matters, the regime label or the adequacy of the model. I think it is the most useful result of this experiment, because it shows the structure separating "the right kind of model" from "a model good enough to rely on", which NSE alone cannot do.

Without the hybrid extension, no mixed basin can be handled, so the extension is essential rather than decorative. With it, 84 mixed basins were handled correctly, 5 were judged seasonal enough for the seasonal strategy, and 11 failed the hybrid assumption check.

On the four CAMELS basins the structure chose the seasonal strategy for the Narraguagus River in Maine (seasonal strength 0.35, CAMELS snow fraction 0.25), the hybrid strategy for the Falling River in Virginia and Brokenstraw Creek in Pennsylvania, and nothing for Marsh Creek in Pennsylvania, where the hybrid assumption held but the hybrid model's validation NSE (0.46) fell just below the 0.5 threshold. None of the four was judged flashy: their Richards–Baker indices (0.17–0.40) are well below the 0.5 threshold calibrated on synthetic basins. This is consistent with the classification literature, which finds that flashiness is not a primary axis of variation among CAMELS basins, and it shows that thresholds calibrated on synthetic data do not transfer. For real basins they should be set from the CAMELS-671 distribution, as quantiles, before any run.

### 6.4 Experiment 2: does the sheaf condition bind?

This experiment isolates the agreement question from Part 3.7. For each of 30 test basins and each of three holes, I ran trials in which k − 1 versions are correct (each a randomly chosen valid method variant) and one has a single injected fault, for k ∈ {1, 2, 3, 5}. The seven fault classes are malformed output, out-of-range values, unit errors, a 15–35% bias on one quantity, plausible hallucination (values drawn from the CAMELS and development populations, with internal consistency preserved), computing on another basin's data, and computing on a truncated window. Clean trials, with all k versions correct, give each detector's false-positive rate. In total there were 9,720 trials. Four detectors were compared: the type check; the type check plus a per-claim plausibility check (each value inside the 1st–99th percentile of the population); the type check plus the gluing test over versions and accepted anchors; and, as the obvious simpler alternative, the type check plus a Bonferroni-corrected pairwise z-test on every shared quantity using the same tolerances.

| Fault class | Type | + plausibility | + pairwise | + gluing test |
|---|---|---|---|---|
| Malformed | 0.94 | 0.95 | 0.94 | 0.94 |
| Out of range | 1.00 | 1.00 | 1.00 | 1.00 |
| Units | 0.48 | 0.76 | 0.76 | 0.76 |
| Bias | 0.33 | 0.55 | 0.68 | 0.67 |
| Plausible hallucination | 0.00 | 0.15 | 0.95 | 0.95 |
| Wrong basin | 0.00 | 0.21 | 0.91 | 0.93 |
| Truncated window | 0.06 | 0.49 | 0.90 | 0.92 |
| Clean (false positives) | 0.00 | 0.10 | 0.015 | 0.015 |

*Detection rates at k = 3, averaged over the three holes. The flashiness hole has no flow-valued fields, so its "units" fault falls back to a bias, which lowers that row. The 6% of malformed outputs not caught are ones where only the optional unit tags were dropped, which does no harm.*

The type check catches the structural faults and nothing else: it detects none of the plausible hallucinations and none of the wrong-basin outputs, which is the same finding as PatchBoard's 43% of false claims getting through a schema. Per-claim plausibility catches some of them but pays for it with a 10% false-positive rate, since an unusual but correct basin looks like a hallucination. Cross-checking versions against each other and against accepted anchors catches 91–95% of the semantic faults at a false-positive rate of 1.5%. Moving from one version to two raises overall detection of faulty trials from 0.57 to 0.88; going beyond three adds nothing.

Three qualifications matter. First, the gluing test and the pairwise test disagreed on fewer than 0.5% of trials. That is what the theory in Part 3.7 predicts: with identity restriction maps and full reports, a global section is the same thing as edge-wise agreement, so the χ² test cannot be expected to beat pairwise checking at detection. What it adds is a single calibrated test for the whole structure, the fused estimate, and localization: at k ≥ 3 it blamed the faulty version in 99.8% of rejections, while at k = 2 it could not do better than chance (39%), because two disagreeing versions are symmetric unless an anchor breaks the tie. The sheaf apparatus will only show its full value with non-identity restriction maps and overlapping partial views, which is the next experiment to build. Second, the clean false-positive rate was not uniform: it was 8% for the seasonality hole on flashy basins, where no annual cycle exists and correct implementations disagree about its period. That is arguably the right behaviour, since it says the claim is not reproducible, but it means a disagreement can signal non-identifiability rather than error. Third, bias is detected only when it exceeds the legitimate spread between methods; recession timescales differ by up to 45% across reasonable methods (consistent with Stoelzle et al. 2013), so a 25% bias on one is invisible to any consistency check.

### 6.5 Experiment 3: wrapping AI holes in determinism

The last experiment runs the whole system with every hole filled by a simulated agent that is correct with probability 1 − e and otherwise fails in one of the seven ways, uniformly. Ninety test basins, two repetitions, four error rates and three wrappers gave 2,160 runs. The wrappers are none (the orchestrator's own type check only), retry (type check with retries up to a budget of nine calls), and the sheaf wrapper with three versions. A run "agrees" if its chosen strategy matches the error-free run on the same basin, and is "silently wrong" if an accepted record for the water balance, seasonality or flashiness differs from the error-free record by more than four method-spread standard deviations.

| Per-call error rate | Agree: none | retry | sheaf3 | Silent: none | retry | sheaf3 | Calls: none | sheaf3 |
|---|---|---|---|---|---|---|---|---|
| 0.0 | 0.89 | 0.91 | 0.97 | 0.03 | 0.02 | 0.02 | 4.0 | 12.0 |
| 0.1 | 0.71 | 0.82 | 0.96 | 0.19 | 0.13 | 0.03 | 3.9 | 13.3 |
| 0.2 | 0.58 | 0.71 | 0.93 | 0.24 | 0.32 | 0.02 | 3.9 | 14.5 |
| 0.3 | 0.48 | 0.60 | 0.91 | 0.40 | 0.39 | 0.01 | 3.8 | 16.1 |

With no wrapper, agreement with the error-free decision falls from 0.89 to 0.48 as the error rate rises to 30%, and 40% of runs accept a silently wrong record. Retrying until the output is well-typed helps a little with decisions and not at all with silent errors, because the errors that survive are the well-typed ones. The sheaf wrapper keeps agreement above 0.90 and silent errors at 1–3% across the whole range, at roughly three to four times the model calls, and abstains on at least one hole in 5% of runs at the highest error rate. These numbers cover the hypothesis stated in the pre-registration.

One result at e = 0 deserves attention. With no injected errors at all, the unwrapped system's decision differed from the reference run 11% of the time, purely because correct agents made different reasonable method choices (a different baseflow filter parameter, a different recession rule) and borderline basins tipped across a threshold. The sheaf wrapper reduced that to 3%, because the fused estimate averages over method choices. Disagreement between correct agents is itself a source of irreproducibility in agentic science, separate from error, and fusion addresses it.

### 6.6 What this shows, and its limits

The experiments support four claims at small scale. A hand-built goal structure with explicit, checked assumptions chooses models that match the evidence about a basin, where score-based selection does not. Justification edges give a clean distinction between a claim being refuted and a claim being invalidated, and the consistency goals catch model-structure errors that NSE misses. Type checks are necessary but catch none of the semantically wrong, well-formed outputs that matter most, and cross-checking redundant versions against accepted results catches about 90% of them at a low false-positive rate. With identity restriction maps the sheaf test is equivalent in power to pairwise checking, and its advantages are calibration, fusion and localization.

The limits are just as clear. The agents are simulated, with uniform failure probabilities; real LLM failures are correlated across versions, so redundancy will help less than it does here, and the experiment should be repeated with real model calls (the `AnthropicBackend` is written for this). The orchestrator's extension rule is fixed, so the claim that the structure "builds more structure" is tested only in a narrow sense. The synthetic generator has three clean archetypes, and the thresholds calibrated on it do not transfer to CAMELS. And the sheaf is over the overlap of contributions, not over the argument itself.

### 6.7 How to reproduce and extend it

```
cd gsn_hydro
export PYTHONPATH=$PWD
python3 -m pytest -q tests                    # 7 tests, a few seconds
cd experiments
python3 exp1_strategy.py                      # Experiment 1, about 5 minutes
python3 exp2_detection.py 10 3                # Experiment 2, about 20 minutes
python3 exp3_wrapper.py 30 2                  # Experiment 3, about 20 minutes
python3 diagrams.py                           # Figures
```

Four extensions follow directly from the results and are each a reasonable unit of Math 199 work.

The first is to make the sheaf bind beyond pairwise checks. Add contributions whose stalks are related by non-identity restriction maps: the runoff ratio from one hole and mean discharge and precipitation from another (q̄ = ρp̄ across holes rather than within one), or a simulated hydrograph's mean against the water balance after a unit conversion. With overlapping partial views, construct cases where every pair agrees and the whole does not glue, and measure whether the gluing test catches them where pairwise checks cannot. This is the experiment that would show the sheaf-theoretic level is more than decoration.

The second is to measure how well models build these structures. Ask a model to write the goal structure for this experiment as JSON, many times and under several prompts, and count the violations with `lint.py`. Graydon and Lehman note that no published study does this with a formal checker. The linter already flags the professor's own top goal, "model the data", as an instruction rather than a claim, which is a small illustration of why the goal and task distinction matters.

The third is real model calls. Replace the simulated agents with the `AnthropicBackend`, keep the same structure and wrapper, and see whether correlated errors across versions break the redundancy argument.

The fourth is to move to CAMELS properly: set thresholds as pre-registered quantiles of the 671-basin distribution, run the structure on all basins with available records, and compare its choices with the published classification of Jehn et al. (2020).

---

## Sources

GSN Community Standard v3: https://scsc.uk/resources/citation_r1386.html · v1: https://www.faa.gov/about/office_org/headquarters_offices/ang/redac/redac-sas-201503-gsn-community-standard-v1.pdf · Odu et al. 2025: https://arxiv.org/html/2410.05488v1 · Yu et al. 2025: https://arxiv.org/html/2511.02203v1 · Hansen and Ghrist, discourse sheaves: https://arxiv.org/abs/2005.12798 · Sivakumar et al.: https://arxiv.org/html/2312.05696v1 · SmartGSN: https://arxiv.org/html/2410.16675v1 · Trusta: https://arxiv.org/pdf/2309.12941 · CoDefeater: https://arxiv.org/html/2407.13717v2 · Graydon and Lehman: https://ntrs.nasa.gov/citations/20250001849 · PLACIDUS: https://arxiv.org/pdf/2407.10345 · ACCESS: https://arxiv.org/pdf/2403.15236 · SACM summary: https://arxiv.org/pdf/1905.02427 · Assurance 2.0: https://arxiv.org/abs/2004.10474 · Denney and Pai 2013: https://ntrs.nasa.gov/api/citations/20140011548/downloads/20140011548.pdf · Alford et al. 2016: https://ijcai.org/proceedings/2016/0429.pdf · Abramsky and Brandenburger: https://arxiv.org/abs/1102.0264 · Abramsky et al. 2015: https://arxiv.org/abs/1502.03097 · Bosca and Ghrist: https://arxiv.org/abs/2601.22431 · Strands Labs: https://strandsagents.com/blog/introducing-strands-labs/ · strands-ai-functions: https://pypi.org/project/strands-ai-functions/ · MAST: https://arxiv.org/abs/2503.13657 · Euser et al. 2013: https://hess.copernicus.org/articles/17/1893/2013/hess-17-1893-2013.pdf · Gupta et al. 2008: https://hdsc.nws.noaa.gov/pub/hdsc/data/papers/articles/HRL_Pubs_PDF_May12_2009/New_Scans_January_2010/Gupta_Wagener_Liu_Reconciling_theory_with_observations_HP_2008.pdf · Clark et al. 2011: https://repository.tudelft.nl/record/uuid:a669f098-4ded-441c-91d3-bd9eceebb784 · Addor et al. 2017 (CAMELS): https://hess.copernicus.org/articles/21/5293/2017/hess-21-5293-2017.pdf · Stoelzle et al. 2013: https://hess.copernicus.org/articles/17/817/2013/hess-17-817-2013.html · Jehn et al. 2020: https://hess.copernicus.org/articles/24/1081/2020/hess-24-1081-2020.html · POPPER: https://arxiv.org/pdf/2502.09858 · Beel et al.: https://arxiv.org/abs/2502.14297

Citations marked unverified in the research notes (Kelly and Weaver 2004 full text, AMLAS, some venues and page numbers) should be checked against the originals before they go into anything submitted.
