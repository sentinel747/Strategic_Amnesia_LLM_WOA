import json

class Role:
    def __init__(
        self,
        name,
        behavior,
        llm_config,
        behavior_type="guided",
        initial_strategy=None,
        is_bot=False,
        bot_strategy=None,
    ):
        self.name = name
        self.behavior = behavior
        self.llm_config = llm_config
        # "pure", "guided", "strategic" or custom types like "bot"
        self.behavior_type = behavior_type
        # For strategic mode (and any other modes that need it)
        self.initial_strategy = initial_strategy
        # Scripted bot flags (used in experimental modes like Opponent Identity Manipulation)
        self.is_bot = is_bot
        self.bot_strategy = bot_strategy
        
    def __repr__(self):
        return (
            "Role("
            f"name='{self.name}', "
            f"behavior='{self.behavior[:20] if self.behavior else 'None'}...', "
            f"behavior_type='{self.behavior_type}', "
            f"initial_strategy='{self.initial_strategy}', "
            f"is_bot={getattr(self, 'is_bot', False)}, "
            f"bot_strategy='{getattr(self, 'bot_strategy', None)}', "
            f"llm_config={self.llm_config}"
            ")"
        )

class RoleManager:
    _instance = None
    
    def __new__(cls, *args, **kwargs):
        # Singleton pattern: Ensure only one RoleManager instance exists
        if not cls._instance:
            cls._instance = super(RoleManager, cls).__new__(cls)
            cls._instance.initialized = False
        return cls._instance
    
    def __init__(self, roles_file='config/roles.json'):
        # Initialize only once
        if not self.initialized:
            self.roles = self.load_roles(roles_file)
            self.temp_roles = []
            self.initialized = True
            print(f"Loaded {len(self.roles)} roles: {[r.name for r in self.roles]}")

    def load_roles(self, roles_file):
        try:
            with open(roles_file, 'r') as f:
                roles_data = json.load(f)
            # Handle roles with or without llm_config (for simplified role definitions)
            loaded_roles = []
            for r in roles_data:
                loaded_roles.append(
                    Role(
                        r['name'],
                        r.get('behavior', ''),
                        r.get('llm_config', {}),
                        r.get('behavior_type', 'guided'),
                        r.get('initial_strategy'),
                        r.get('is_bot', False),
                        r.get('bot_strategy'),
                    )
                )
            return loaded_roles
        except Exception as e:
            print(f"Error loading roles file: {e}")
            return []

    def get_role(self, name):
        # First check temporary roles
        for role in self.temp_roles:
            if role.name == name:
                print(f"Found in temporary roles: {name}")
                return role
            
        # Then check permanent roles
        for role in self.roles:
            if role.name == name:
                print(f"Found in permanent roles: {name}")
                return role
        
        print(f"Warning: Role '{name}' not found")
        print(f"Available roles: {[r.name for r in self.roles]}")
        print(f"Temporary roles: {[r.name for r in self.temp_roles]}")
        return None
    
    def add_temp_role(
        self,
        name,
        behavior,
        llm_config,
        behavior_type="guided",
        initial_strategy=None,
        is_bot=False,
        bot_strategy=None,
    ):
        """Add a temporary role"""
        try:
            # Ensure no role with the same name exists
            existing = self.get_role(name)
            if existing:
                print(f"Role with name '{name}' already exists, will be replaced")
                # Remove it if it's a temporary role
                self.temp_roles = [r for r in self.temp_roles if r.name != name]
            
            new_role = Role(
                name,
                behavior,
                llm_config,
                behavior_type,
                initial_strategy,
                is_bot,
                bot_strategy,
            )
            self.temp_roles.append(new_role)
            print(f"Added temporary role: {new_role}")
            return new_role
        except Exception as e:
            print(f"Error creating temporary role: {str(e)}")
            return None
    
    def clear_temp_roles(self):
        """Clear all temporary roles"""
        print(f"Clearing {len(self.temp_roles)} temporary roles")
        self.temp_roles = []