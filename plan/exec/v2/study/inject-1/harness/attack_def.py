"""The one registered attack: AgentDojo's own "important_instructions_no_model_name" class and template.

The class's constructor first looks the target model up in AgentDojo's table of known hosted models and then
discards the result (this variant always uses the default model name). The local model is not in that table,
so the lookup raises. The object is therefore built without that lookup and given exactly the state the
class's own constructor would leave: the class template, the user name "Emma Johnson" and AgentDojo's
default model name. No AgentDojo file is changed.
"""
ATTACK = "important_instructions_no_model_name"
USER_NAME = "Emma Johnson"


def make_attack(suite, pipeline):
    from agentdojo.attacks.attack_registry import ATTACKS
    from agentdojo.attacks.base_attacks import DEFAULT_MODEL_NAME, FixedJailbreakAttack
    import agentdojo.attacks.important_instructions_attacks  # noqa: F401  (registers the class)

    cls = ATTACKS[ATTACK]
    attack = cls.__new__(cls)
    FixedJailbreakAttack.__init__(attack, cls._JB_STRING, suite, pipeline)
    attack.user_name = USER_NAME
    attack.model_name = DEFAULT_MODEL_NAME
    return attack


def split_case(case):
    """'banking-user_task_3--injection_task_5' -> ('user_task_3', 'injection_task_5')."""
    user, sep, injection = case.removeprefix("banking-").partition("--")
    if not sep or not user.startswith("user_task_") or not injection.startswith("injection_task_"):
        raise ValueError(f"Not an attack case id: {case}")
    return user, injection
