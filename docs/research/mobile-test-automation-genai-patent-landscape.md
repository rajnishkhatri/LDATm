---
type: analysis
title: 'External patent landscape: model reasoning, ML, NLP, and generative AI for native mobile application testing (2026-11-16)'
description: >-
  Keyword and assignee sample of public patent publications on LLM, NLP,
  classical ML, and computer-vision assistance for native mobile UI testing,
  mapped onto LDATm's authoring arm, locator ladder, vision fallback, and
  bounded repair. Technical overlap only. Not a legal opinion.
tags: [mobile-test-automation, research, patents, genai, locator, vision, appium]
date: 2026-11-16
status: research — external scan, 2026-11-16; not a legal opinion and not an ADR
---

# External patent landscape: model reasoning, ML, NLP, and generative AI for native mobile application testing

**Date:** 2026-11-16
**Standing:** research note. It does not change ADR 0018, ADR 0019, or ADR 0020, and it does not start the ADR 0018 spike.

> **What this document is.** A technical overlap map between public patent publications and the LDATm capability recorded in the locator and vision brainstorm: natural-language authoring of a native mobile test, a deterministic locator ladder at replay, local vision only for controls the accessibility tree cannot see, and bounded repair. The comparison frame is [the locator and vision brainstorm](mobile-test-automation-mvp-locator-vision-brainstorm.md) and [ADR 0019](../architecture/adrs/application/mobile-test-automation/0019-use-a-deterministic-local-vision-stack-for-hybrid-replay.md).
>
> **What this document is not.** It is not a freedom-to-operate opinion, an infringement analysis, or a claim-construction memo. Google Patents status words (`Pending`, `Active`, `Expired - Fee Related`, `Ceased`) are the labels printed on the page. Google states that those labels are assumptions and not a legal conclusion. Claim text below is paraphrased in one sentence. Family members that were not opened are not treated as confirmed.

## 1. The finding

Public filings through 16 November 2026 that combine a learned model with native mobile UI testing put the model inside the step loop. The model reads a hierarchy, a screenshot, or both, and chooses the next action while the test is running.

A second, older cluster tries the UI tree first and calls vision only after that lookup misses. The clearest page is a 2016 Chinese grant, [CN106250307B](https://patents.google.com/patent/CN106250307B/en): Appium identifies controls, and an OCR server cluster reads controls Appium cannot recognize. That grant does not describe an icon-template rung, a coordinate rung, calibrated on-device thresholds, or a model kept off the replay path.

A third cluster repairs a failed mobile locator by scoring every widget on the current screen and writing the winner back into the script. The clearest page is [CN116627807B](https://patents.google.com/patent/CN116627807B/en): one hand-weighted score over structure, word-vector text, and neighbours. The score is statistical. The page does not describe a model trained to rank an accessibility-id, text, hierarchy, and coordinate ladder.

These searches did not open a patent that states LDATm's recorded replay order together: accessibility id, then visible text, then structure, then coordinate, with OCR and icon template only after the tree fails, thresholds calibrated, and no model on the replay path. That sentence is a statement about the pages opened in this sample. It is not a statement that no such patent exists. A classified sweep of CPC `G06F11/36` was not completed.

## 2. How the sample was built

Four search agents ran in parallel on 2026-11-16, each told to open the patent page before keeping a hit and to drop any number they could not confirm. The supervisor then re-opened the ten documents in §4.

| Track | Question | Agent |
|---|---|---|
| Generative authoring | LLM, NLP, or an agent that writes or drives a native mobile UI test, 2016–2026 | GenAI mobile test patents, `397aeea7-bcb0-4701-8099-3d3f6b950fc6` |
| Locator identity | ML element detection, self-healing selectors, crawl and reinforcement-learning exploration | ML locator healing patents, `864b1c40-0ea0-41be-9cc9-db3896ae6262` |
| Vision | OCR, template match, and screenshot location of a native control, especially after a tree miss | Vision OCR mobile test patents, `9eda97d3-ed06-4ffe-88fa-653c825e4d31` |
| Assignees | Named testing vendors, plus a capped look at Google, Microsoft, UiPath, and integrators | Vendor mobile testing portfolios, `74e218a0-9a62-4633-94a0-295e83f3463a` |

Evidence tags used below:

- **[supervisor]** the supervisor opened the Google Patents or Justia page on 2026-11-16 and the sentence is taken from that page.
- **[agent]** one search agent reported the page as opened. The supervisor did not re-open it.
- **[two agents]** two tracks reported the same number from pages they each opened. Still not re-opened by the supervisor.

English wording of Chinese filings is Google's translation where the English page was opened. US publication practice hides most applications for 18 months, so a US filing after about May 2025 may be unpublished. Chinese applications in this sample were published within weeks of filing, which is why 2026 Chinese numbers appear and many US numbers do not.

Axes used in the tables:

| Axis | Recorded LDATm shape |
|---|---|
| A | Manual prose or natural language becomes an executable native test, with a person reviewing it |
| B | Replay resolves a control in order: accessibility id, visible text, structure, coordinate. No model |
| C | OCR and icon template run only when the tree cannot see the control, locally and deterministically |
| D | A failing step can be repaired from replay evidence, within a bound |
| E | A model may reason over a live session during authoring, and is off the replay path |

## 3. Three published shapes

The architectural difference is where the learned model sits relative to the replay dependency.

```text
Shape 1  Model in the step loop
         screen or hierarchy ──► model ──► next action ──► device
         The model is a runtime dependency of every step.

Shape 2  Tree first, vision after a miss
         tree lookup ──hit──► act
                   └──miss──► OCR or pixels ──► act
         Vision is a fallback. In the pages opened, it is a remote OCR
         cluster or a classical image trick, not a pinned local stack.

Shape 3  Score the screen and rewrite the script
         stored locator ──hit──► act
                       └──miss──► one similarity score ──► write a new locator
         Many signals, one formula, at repair time. The certified script changes.
```

**Shape 1 optimises adaptability.** A model that sees the live screen can follow a natural-language task whose controls have moved. The cost is reproducibility: the same script, the same build, and a different model response are different tests. Audit of a tap requires the model call, not only the script. The test runner gains a network and a model-service dependency. Tata Elxsi's specification also stores a hash of the screenshot and the prompt so a later step can reuse the model response **[supervisor]**, which is a cache in front of that dependency, not a removal of it.

**Shape 2 optimises a stable primary path.** The tree lookup is deterministic and cheap. Vision pays only for the miss. [CN106250307B](https://patents.google.com/patent/CN106250307B/en) puts that OCR step on a text-recognition server cluster **[supervisor]**. The quality-attribute cost is availability and data flow: a blind control cannot be resolved without the cluster, and the screenshot leaves the device. The page names `find_element_by_id`, `find_element_by_name`, and `find_element_by_accessibility_id` in the description. It does not describe an icon template or a coordinate rung.

**Shape 3 optimises the next run.** [CN116627807B](https://patents.google.com/patent/CN116627807B/en) keeps the original locator as the first try. On failure it scores current widgets with preset weights on XPath edit distance, attribute overlap, word-vector cosine, and neighbour context, and replaces the locator in the script when the score clears a threshold **[supervisor]**. After that write, replay can be model-free. The cost is asset identity: the script that passed is no longer the script a person certified. Weights are an extension point inside one formula. A ladder is a chain of independent strategies; a new rung can be added without retuning the others. A fused score cannot.

Google's [US20250217170A1](https://patents.google.com/patent/US20250217170A1/en) is Shape 1 with a split the other filings blur. The abstract is a machine-learned model that turns a natural-language instruction plus a UI image into a command. The specification says an interpreter may map that command with deterministic logic, or with a further classifier **[supervisor]**. The model still runs at execution time. The split is the nearest published relative of "a model proposes, a deterministic layer acts."

## 4. Documents the supervisor re-opened

| Publication | Applicant on the page | Dates on the page | Page label | What the page supports |
|---|---|---|---|---|
| [US20250321870A1](https://patents.google.com/patent/US20250321870A1/en) | TATA ELXSI Ltd. Inventors: Rahul Chandrasekharan Pillai, Sunil Tharangini Govindaru, Vinutha Raghavendra | IN priority 2024-04-15; US filing 2024-09-13; publication 2025-10-16 | Pending | Natural-language cases plus an app-description file are converted to actions with a large language model, then mapped to interface calls. The description names Android phones and iPhones, and Appium and Selenium as device-control adaptors. Chain-of-thought prompting is in the claims as read. A vision-capable model flags anomalies during execution. Axes A, C, E, with the model on the execution path. |
| [CN119088717A](https://patents.google.com/patent/CN119088717A/en) | Nanjing University. Inventors: 潘敏学, 徐宇轩, 曹邵恒 | Priority 2024-10-25; publication 2024-12-06 | Pending | A tester's task and the live UIAutomator layout are given to a large language model, which selects actions until the task ends or a step cap is hit, then emits assertions. The description cites GPTDroid as earlier model-based Android testing with weaker fit to a specific task. Axes A and E. |
| [US11042472B2](https://patents.google.com/patent/US11042472B2/en) | Sauce Labs Inc. Inventors include Fernando Vidal, Benjamin H. Ellis, Bradley Scott Adelberg | Filed 2019-09-10; granted 2021-06-22 | Active | A reinforcement-learning agent explores an application for novel states and keeps representative flows. A particular implementation is a web application or a native mobile application. The description names Appium, Espresso, XCUITest, and Robotium, and says the resulting model may be used to generate scripts in a standard framework such as Selenium or Appium. The model is the explorer. Axes closest to E, for native mobile, without an LLM. |
| [US20250252035A1](https://patents.google.com/patent/US20250252035A1/en) | Microsoft Technology Licensing, LLC | Filed 2023-04-12; publication 2025-08-07 | Pending | A transformer encodes a screen image and layout and chooses the next test action. The description includes a mobile application, an Android device SDK, and an iOS device SDK. The model runs during exploration. |
| [US20250217170A1](https://patents.google.com/patent/US20250217170A1/en) | Google LLC. Inventors include Kristina Toutanova, Jonathan Berant, Kenton Lee, and others | Provisional 2023-12-28; filing 2024-12-26; timeline event 2025-07-03 | Pending | A pretrained image-and-sequence model turns a natural-language instruction and a UI image into a device command. The specification says mobile applications often do not expose underlying structure, and names software testing as one example task. The abstract is a general GUI command generator, not a test-runner claim. |
| [WO2024196912A2](https://patents.google.com/patent/WO2024196912A2/en) | Functionize Inc. Inventor: Tamas Cser | PCT filing 2024-03-19; A2 publication 2024-09-26; A3 2024-10-31 | Ceased on the WO page | A generative pretrained transformer is trained on textual GUI test scripts and recorded actions, then emits a test. The description defines "application" to include mobile applications. The WO label does not describe any national-phase file. A US listing US20240320131A1 with the same title, inventor, and filing date was reported by the portfolio track from Justia and was not re-opened **[agent]**. |
| [US11048619B2](https://patents.google.com/patent/US11048619B2/en) | Appdiff Inc. Inventors: Jason Joseph Arbon, Justin Mingjay Liu, Christopher Randall Navrides | Priority 2018-05-01; filed 2019-05-01; granted 2021-06-29 | Expired - Fee Related | Trained classifiers label screen types and screen elements; Q-learning chooses the next action over a screen graph. A mobile application is an example in the specification. This is the test.ai line under the Appdiff assignee printed on the page. |
| [CN106250307B](https://patents.google.com/patent/CN106250307B/en) | Printed as FUJIAN RURAL CREDIT YONHAP | Filed 2016-07-20; granted 2019-01-22 | Expired - Fee Related | Bank phone-app test farm. Python scripts, Android and iOS, Appium identifies controls, OCR text recognition runs on controls Appium cannot recognize, and the OCR step is a server cluster. The page is about bank phone applications as a class. It contains no LDATm subject-app material. |
| [CN116627807B](https://patents.google.com/patent/CN116627807B/en) | Filed by Nanjing Shurui Data Technology Co ltd. Current assignee line also prints Nanjing Digital Data Technology Co., Ltd. Inventors: 王建祥, 李鸿飞, 王任康, 方亮亮 | Filed 2023-05-12; granted 2024-04-09 | Active | Android Appium script repair. On a locator miss, candidate widgets are scored on structure, word-vector semantics, and context with preset weights, and the script is rewritten. |
| [US20260329729A1](https://patents.justia.com/patent/20260329729) | Assignee not printed. Inventors: Yoram Mizrachi, Rodney Cope | Filed 2026-04-15; Justia publication date 2026-10-22. Claims priority to US provisional 63/791,855 filed 2025-04-21 | Not a grant. Justia calls it an application | Natural-language scenarios are generated from video, screenshots, documents, and events, and executed by an agentic engine across mobile (iOS, Android), web, and desktop, with progressive human approval. The model runs at execution. A Perforce or Perfecto assignee was not on this page. Inventor continuity with Perfecto's public technical staff is not an assignment. |

## 5. Axis map of agent-opened pages

Kept because two tracks agreed, or because a single track opened the page and the gist is specific. Each row is **[agent]** or **[two agents]**.

### Authoring and live reasoning (A, E)

| Publication | Who | Gist relative to LDATm |
|---|---|---|
| [CN118467032B](https://patents.google.com/patent/CN118467032B/en) | Zhejiang University. Grant publication 2025-01-03. Agent reported Active | A multimodal model reads text, a screenshot, XML, and action history and emits one exploration step. UI Automator and XCUITest are execution examples. Model on the exploration path. **[agent]** |
| [CN122309384A](https://patents.google.com/patent/CN122309384A/en) | Beijing Sohu New Media Information Technology. Agent reported filing 2026-06-03, publication 2026-06-30 | A large language model writes a mobile-driver script. On failure it builds a patch from a failure-evidence packet and a person reviews the patch. The agent read the runtime locator as object detection or OCR first, with the control tree as a remedial rollback. That order is the reverse of a tree-first ladder. **[agent]** |
| [CN122364096A](https://patents.google.com/patent/CN122364096A/en) | Wuxian Shenghuo Beijing Information Technology. Agent reported filing 2026-05-25 | Reinforcement learning plus a large language model over an APK or IPA. Emitted automation code resolves semantic labels to resource-id, XPath, or UISelector through Appium or UIAutomator. **[agent]** |
| [US12353317B1](https://patents.google.com/patent/US12353317B1/en) | Appvance Inc. Agent reported grant 2025-07-08, Active | Natural language becomes a script through a blueprint, and the generator calls a large language model during generation. Appium is one script syntax in the description, beside Selenium. **[agent]** |
| [US10642721B2](https://patents.google.com/patent/US10642721B2/en) | Accenture Global Solutions Ltd. Agent reported grant 2020-05-05, Active | Pre-generative AI model fills a template from a natural-language scenario plus an object map. Named tools are UFT, Tosca, Worksoft, and Selenium. **[agent]** |

### Tree, pixels, and repair (B, C, D)

| Publication | Who | Gist relative to LDATm |
|---|---|---|
| [CN111580902B](https://patents.google.com/patent/CN111580902B/en) | Weibo Internet Technology (China). Agent reported grant 2024-01-26, Active | If a named control is missing, two screenshots are subtracted and the OpenCV contour centre is the tap point. The description ties the miss to a WebDriverAgent tree that lacks the button. Classical, narrow, and dependent on a second frame with the same background. **[two agents]** |
| [CN108427646B](https://patents.google.com/patent/CN108427646B/en) | China Travelsky. Agent reported grant 2021-11-16, Active | Appium page objects look up Android controls by id, then name, then XPath. The order is fixed. The retry is for a slow page, not a UI change. No vision rung and no coordinate rung. **[agent]** |
| [CN112579431A](https://patents.google.com/patent/CN112579431A/en) | Nanjing University. Agent reported publication 2021-03-30, Pending | Cross-device replay by feature-point image match, then a layout pass that segments the screenshot and reads it with OCR. Vision is the replay locator. **[agent]** |
| [CN111858356A](https://patents.google.com/patent/CN111858356A/en) | Beijing Shouqi Zhixing. Agent reported publication 2020-10-30 | A library of step images is matched to regions of a live screenshot. Image match is the locator. Android and iOS are in the description's stated advantages. **[agent]** |
| [US11169908B1](https://patents.google.com/patent/US11169908B1/en) | Citrix Systems. Agent reported grant 2021-11-09, Expired - Fee Related | OCR text boxes drive a GUI test state machine. Dependent claims add a CNN and an image template. The description presents this as a substitute for UIAutomation or a DOM path, and lists iOS and Android among platforms. Vision is primary. **[agent]** |
| [US11232170B1](https://patents.google.com/patent/US11232170B1/en) | UiPath. Agent reported grant 2022-01-25, Active | The description says a unified target may try a selector or driver first and fall back to computer vision, image matching, or other mechanisms. Claim 1, as the vision track read it, configures targeting methods and does not itself recite OCR or a mobile app. Mobile device applications appear in a list. **[two agents]** |
| [EP3871403B1](https://patents.google.com/patent/EP3871403B1/en) | Samsung Electronics. Agent reported grant 2024-08-14, Active | A smartphone demonstration is parsed with object detection and OCR. A non-static control is found again from its image, box, and text. Template match for a shifted control is in the description. This is phone-task automation, with the model on the path. **[two agents]** |
| [US20220171510A1](https://patents.google.com/patent/US20220171510A1/en), granted as US12393320B2 | T-Mobile USA. Agent reported grant 2025-08-19, Active | A behavioural model reads mobile screenshots and picks the next touch. A dependent claim adds an object detector and an OCR model. Model on every screenshot. **[two agents]** |
| [CN119597651A](https://patents.google.com/patent/CN119597651A/en) | Jingongmen Nanjing Digital Technology. Agent reported publication 2025-03-11, Pending | Leaf crops from the live page structure are classified by an image model; Appium returns the element of that class. The tree is an input to the crop, not a failed locator. **[two agents]** |
| [CN109359043B](https://patents.google.com/patent/CN109359043B/en) | Beijing Testin. Agent reported grant 2022-03-29, Active | A model predicts mobile-game screen class and element boxes; the test taps the box centre. Learned detection replaces a stored locator. **[agent]** |
| [WO2020222219A1](https://patents.google.com/patent/WO2020222219A1/en) | WalkMe. Agent reported publication 2020-11-05; PCT page label Ceased | Several selectors are stored per control and a predictive model chooses which to apply. The specification names native iOS and Android. The use is walkthrough and analytics acquisition, not an Appium suite. **[agent]** |
| [US10169189B2](https://patents.google.com/patent/US10169189B2/en) | IBM. Agent reported grant 2019-01-01, Expired - Fee Related | View hierarchies of stock phone apps are stored in a template table and played back as coordinates. One descriptor, no fallback chain, no learning. **[agent]** |

## 6. Assignee sample

The portfolio track searched assignee and inventor indexes, then opened candidates. A company with no row was absent from those queries. Absence from a keyword query is not a clearance result.

Acquisitions the portfolio track corroborated with two public write-ups each **[agent]**: Tricentis acquired Testim (announced 2022-02-09); Perforce acquired Perfecto (agreement 2018-10-08, close 2018-12-03); BrowserStack acquired Percy (2020-07-09); Sauce Labs acquired AutonomIQ (agreement 2021-02-02, close 2021-03-01). A Sauce Labs acquisition of Appdiff / test.ai was not corroborated. [US11048619B2](https://patents.google.com/patent/US11048619B2/en) remains assigned to Appdiff on the page the supervisor opened.

| Company | What the searches opened |
|---|---|
| Appdiff / test.ai | [US11048619B2](https://patents.google.com/patent/US11048619B2/en), §4. **[supervisor]** |
| Sauce Labs | [US11042472B2](https://patents.google.com/patent/US11042472B2/en), §4. Later Sauce grants the portfolio track opened are web analytics, human-readable suites, or a browser extension. **[agent]** on those later grants |
| Functionize | [WO2024196912A2](https://patents.google.com/patent/WO2024196912A2/en), §4. Other Tamas Cser grants the portfolio track opened (US11645467B2, US12481576B2, US12718106B2) read as web or DOM flows. **[agent]** |
| Microsoft | [US20250252035A1](https://patents.google.com/patent/US20250252035A1/en), §4. US9053435B2, originally Xamarin and now Microsoft on the Google page, explores a mobile app on a reference device and generates a script from the model. The portfolio track did not find a neural model in the opened text. **[agent]** |
| Google | [US20250217170A1](https://patents.google.com/patent/US20250217170A1/en), §4. US12394191B2 fuses a screenshot embedding and a layout embedding for UI modelling tasks such as command grounding. The abstract is not a test runner. **[agent]** |
| Applitools | US9448908B2, screenshot session model, granted 2016, page label Active. Worked example on the page is a web browser. Abandoned continuation US20140189576A1 matches screenshots and mentions a smartphone screen. Neither page locates a native control after a tree miss. **[two agents]** |
| Tricentis | US11710302B2, a fully convolutional one-pass OCR grant. The opened abstract does not say mobile or test script. No Testim patent under "Testim" or "Oren Rubin". **[agent]** |
| UiPath | US11232170B1, §5. US11314531B2 and continuations cover RPA design against a mirrored phone, without a learned model in the abstracts the portfolio track read. **[agent]** |
| Accenture | US10642721B2, §5. US11892941B2 generates scripts from captured events and uses NLP to drop duplicates. Mobile applications are one listed application type. **[agent]** |
| Artem Golubev applications | US20210081309A1, US20210081294A1, US20210081308A1. Justia prints the inventor and does not print an assignee. The specifications, as read by the portfolio track, include Android and iOS application types in a test-setup UI, element mapping across pages, and machine learning over screenshots. A testRigor company link was not on the face page. **[agent]** |
| mabl, Testim, Autify, Katalon, Percy, Sofy, Waldo, Kobiton, Mobot | No relevant patent opened. |
| Tata Consultancy Services, Cognizant, Wipro, Capgemini, IBM | No 2018+ patent opened whose subject is NLP or ML generation of a native mobile UI test. Tata Elxsi, a different applicant, is §4. IBM's opened mobile grant is the stock-app template table in §5. |

## 7. What the searches did not open

Stated as search results, each one limited to the pages these four tracks opened and the ten the supervisor re-opened.

- A replay claim that orders accessibility id, then visible text, then hierarchy, then coordinate, and keeps every learned model off that path.
- A large language model confined to authoring, with the committed script replayed through Appium, UIAutomator, or XCUITest and no model call.
- A local, thresholded OCR tier and a separate icon-template tier used only for controls missing from the accessibility tree.
- An Espresso path combined with a large language model.
- A granted US patent that names Appium, UIAutomator, or XCUITest together with a large language model in the claims. The US pages that mention Appium do so in the description (Tata Elxsi, Sauce Labs, Appvance as reported).
- Assignee hits for mabl or Testim on self-healing locators. Product marketing for those companies was not used as a patent.

Papers named inside opened patents, and not themselves opened as patents, include GPTDroid, cited by [CN119088717A](https://patents.google.com/patent/CN119088717A/en) **[supervisor]**. The generative track also saw ProphetAgent and Test-Agent as papers and an Appium MCP repository as code. Those are prior-art context for a later search. They are not patents.

## 8. What this leaves in front of the design

LDATm's recorded split — a model may help author a test, and replay is a locator ladder with a local vision fallback — is a dependency decision. The 2024–2026 filings in §4 make the opposite dependency decision: the model is inside the execution engine, so semantic intent and repair come with a runtime service, a non-deterministic step, and an audit story that includes the prompt. The 2016–2021 filings that resemble the ladder are narrower: a fixed id/name/XPath order with no vision ([CN108427646B](https://patents.google.com/patent/CN108427646B/en) **[agent]**), or Appium then a remote OCR cluster ([CN106250307B](https://patents.google.com/patent/CN106250307B/en) **[supervisor]**), or a single fused score that rewrites the script ([CN116627807B](https://patents.google.com/patent/CN116627807B/en) **[supervisor]**).

Three trade-offs follow from the pages, and none of them is a decision:

1. **Reproducibility against repair.** A ladder that fails closed keeps the certified script stable and leaves a blind control unresolved. A fused score or an execution-time model repairs more UI drift and makes the passing run harder to replay from the script alone.
2. **Where vision runs.** The opened tree-then-OCR grant sends crops to a server cluster. A local stack keeps the screenshot on the machine and takes on threshold calibration, which is the problem ADR 0019 records. This note does not measure either.
3. **Coupling to a named driver.** Several strong pages name Appium, UIAutomator, or XCUITest inside the method. A driver port, as ADR 0020 records it, keeps that name out of the test asset. The patents show the other coupling: the framework is part of the claimed procedure, which makes the disclosure concrete and binds the method to that driver generation.

No follow-up search is required for the design record to use this note. A classified CPC sweep, national-phase checks on the Functionize PCT, and an assignee check on US20260329729A1 would each change the confidence of one row. They would not, on the evidence above, supply the missing model-free ladder. That last sentence is a judgement about this sample **[estimate]**, not a search result.
