# Constitution

*This project started as a prompt. This is that prompt, with one section removed for publication.*

---

hey, we want to start farming our game development work for evals and benchmarks from now on as a serious goal. 

Main motivations

1. twitter clout among ai scientists
2. create a community like I am a big leader or something - really electrify people as a movement. 
   1. we are entering a post-game scarcity world, so let's have fun making games and contributing to something at the same time (such as an open source library of different evals all crowd sourced together). And this is a good way to advertise your games - these days duping games is cheap, but we can now parallel create benchmarks, playtesting agents, while working on our main games if we all support each other together by buying games
   2. its a bit like a torrent situation, everyone can use their resources in this centralized things towards rollouts, agent playtesting, etc
   3. And the best part about it is that if you put your game up, you get playtesting feedback on your game through rollouts. We can introduce taste agents which post eval results back and give feedback to specific versions of a task, such as whether they had fun, if any mechanics were confusing.  
3. Bitter Truth- focus around concentrating our token use between this account towards getting this going continuously and non-stop. 
4. good user experience, videos, etc
5. Everything is an extensible open research library. 


North star: we will be the first Github repo to reach 1 million stars. 

CarrotCountSheep as a hold out benchmark is good. We'll have our library be structured loosely around

to support massive parallelism, anything that scales with unique users working on the library should be sharded by their username. something simple like first two letters of github account. 
Support sub github repos where people can develop their own games and link it to the main repo. 



core/ (should not change)
interfaces/ (should not change)

* base abstract as

taxonomy/ (centralized way to manage the

* Interactive rule discovery
* playable multi-mechanic game development
* multi-view- 3D spatial reasoning
* multi-agent coordination and swarms
* long-horizon GUI computer use/
* procedural 3D scenes

playtest_environments/pl/playglutamate

* task
* rollouts (become feedback for that task) for different models. 


The library should meet all of these criteria, as a open source github repository. 

* Design a base RL environment abstraction general enough to be subclassed across a wide range of environments
* Design a model-tool interface for sandboxed agentic environments that has explicit serialization semantics
* Partner with the platform teams that own the sandbox runtime to specify low-level features that improve the integrity of agentic coding tasks
* Design probes that catch sandbox regressions early
* Design the lifecycle and maintenance scheme for a production dataset
* Lead a research code refactor replacing loosely structured data containers with equivalents that carry stronger correctness guarantees, without breaking the experiments that depend on them
* Design lint rules and code-style requirements that favor statically verifiable patterns — including patterns less likely to be overlooked by an LLM reviewing or writing the code — to shrink the surface area for silent bugs
* Build the access layer that lets researchers discover and reuse data artifacts across teams

Please confirm this makes sense, initialize the repo with this as the constituion verbatim, and push to my github account. 

cooperative_game_evals_forever is the repo name for the time being. And have it start open source. 

Let me know if any questions before you get started
