import hashlib
import json
from time import time
from typing import Dict, List, Any

class Block:
    """Represents a single block in the blockchain"""
    
    def __init__(self, index: int, votes: List[Dict[str, Any]], previous_hash: str, timestamp: float = None):
        self.index = index
        self.votes = votes  # List of vote transactions
        self.previous_hash = previous_hash
        self.timestamp = timestamp or time()
        self.nonce = 0
        self.hash = self.calculate_hash()
    
    def calculate_hash(self) -> str:
        """Calculate SHA-256 hash of the block"""
        block_string = json.dumps({
            "index": self.index,
            "votes": self.votes,
            "previous_hash": self.previous_hash,
            "timestamp": self.timestamp,
            "nonce": self.nonce
        }, sort_keys=True)
        return hashlib.sha256(block_string.encode()).hexdigest()
    
    def mine_block(self, difficulty: int):
        """Mine the block using Proof of Work"""
        target = "0" * difficulty
        while self.hash[:difficulty] != target:
            self.nonce += 1
            self.hash = self.calculate_hash()
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert block to dictionary"""
        return {
            "index": self.index,
            "votes": self.votes,
            "previous_hash": self.previous_hash,
            "timestamp": self.timestamp,
            "hash": self.hash,
            "nonce": self.nonce
        }


class Blockchain:
    """Blockchain implementation for storing votes"""
    
    def __init__(self, difficulty: int = 2):
        self.chain: List[Block] = [self.create_genesis_block()]
        self.pending_votes: List[Dict[str, Any]] = []
        self.difficulty = difficulty
        self.mining_reward = 0
    
    def create_genesis_block(self) -> Block:
        """Create the first block in the chain"""
        return Block(0, [], "0")
    
    def get_latest_block(self) -> Block:
        """Get the most recent block in the chain"""
        return self.chain[-1]
    
    def add_vote(self, vote: Dict[str, Any]):
        """Add a vote to pending votes"""
        self.pending_votes.append(vote)
    
    def mine_pending_votes(self):
        """Mine pending votes into a new block"""
        if not self.pending_votes:
            return None
        
        block = Block(
            len(self.chain),
            self.pending_votes.copy(),
            self.get_latest_block().hash
        )
        block.mine_block(self.difficulty)
        self.chain.append(block)
        self.pending_votes = []
        return block
    
    def get_balance(self, voter_id: str, election_id: int) -> bool:
        """Check if a voter has already voted in an election"""
        for block in self.chain:
            for vote in block.votes:
                if vote.get('voter_id') == voter_id and vote.get('election_id') == election_id:
                    return True
        return False
    
    def get_vote(self, voter_id: str, election_id: int) -> Dict[str, Any]:
        """Get a specific vote from the blockchain"""
        for block in self.chain:
            for vote in block.votes:
                if vote.get('voter_id') == voter_id and vote.get('election_id') == election_id:
                    return vote
        return None
    
    def get_election_results(self, election_id: int) -> Dict[str, int]:
        """Get vote counts for all candidates in an election"""
        results = {}
        for block in self.chain:
            for vote in block.votes:
                if vote.get('election_id') == election_id:
                    candidate_id = vote.get('candidate_id')
                    if candidate_id:
                        results[candidate_id] = results.get(candidate_id, 0) + 1
        return results
    
    def is_chain_valid(self) -> bool:
        """Validate the integrity of the blockchain"""
        if len(self.chain) == 0:
            return False
        
        # Validate genesis block
        genesis = self.chain[0]
        if genesis.index != 0 or genesis.previous_hash != "0":
            return False
        if genesis.hash != genesis.calculate_hash():
            return False
        
        # Validate all subsequent blocks
        for i in range(1, len(self.chain)):
            current_block = self.chain[i]
            previous_block = self.chain[i - 1]
            
            # Check if current block's hash is valid
            if current_block.hash != current_block.calculate_hash():
                return False
            
            # Check if previous hash matches
            if current_block.previous_hash != previous_block.hash:
                return False
        
        return True
    
    def get_chain(self) -> List[Dict[str, Any]]:
        """Get entire blockchain as list of dictionaries"""
        return [block.to_dict() for block in self.chain]
    
    def get_pending_votes_count(self) -> int:
        """Get count of pending votes"""
        return len(self.pending_votes)
    
    def get_validation_error(self) -> str:
        """Get detailed validation error message"""
        if len(self.chain) == 0:
            return "Chain is empty"
        
        # Validate genesis block
        genesis = self.chain[0]
        if genesis.index != 0:
            return f"Genesis block has invalid index: {genesis.index}"
        if genesis.previous_hash != "0":
            return f"Genesis block has invalid previous_hash: {genesis.previous_hash}"
        if genesis.hash != genesis.calculate_hash():
            return "Genesis block hash mismatch - block may have been tampered with"
        
        # Validate all subsequent blocks
        for i in range(1, len(self.chain)):
            current_block = self.chain[i]
            previous_block = self.chain[i - 1]
            
            if current_block.hash != current_block.calculate_hash():
                return f"Block #{current_block.index} hash mismatch - block may have been tampered with"
            
            if current_block.previous_hash != previous_block.hash:
                return f"Block #{current_block.index} previous_hash doesn't match block #{previous_block.index} hash - chain link broken"
        
        return "Chain is valid"
    
    def repair_chain(self):
        """Repair the blockchain by recalculating hashes (use with caution)"""
        if len(self.chain) == 0:
            return
        
        # Fix genesis block if needed
        genesis = self.chain[0]
        if genesis.index != 0 or genesis.previous_hash != "0":
            # Reset genesis block
            self.chain[0] = self.create_genesis_block()
        
        # Recalculate all block hashes
        for i in range(len(self.chain)):
            if i == 0:
                # Genesis block - just recalculate hash
                self.chain[i].hash = self.chain[i].calculate_hash()
            else:
                # Update previous_hash and recalculate hash
                self.chain[i].previous_hash = self.chain[i-1].hash
                self.chain[i].hash = self.chain[i].calculate_hash()
                # Remine the block if it was previously mined
                if self.chain[i].nonce > 0:
                    self.chain[i].mine_block(self.difficulty)

