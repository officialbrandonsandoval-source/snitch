import React, { useCallback, useState } from 'react';
import { SafeAreaView, StyleSheet, Text, View, Alert } from 'react-native';
import TriggerButton from '../components/TriggerButton';
import CredScoreBadge from '../components/CredScoreBadge';
import useSnitchAuth from '../hooks/useSnitchAuth';
import { startVoiceTrigger, stopVoiceTrigger } from '../services/voiceTrigger';
import { globalStyles, COLORS } from '../theme';
import { useNavigation } from '@react-navigation/native';
import { StackNavigationProp } from '@react-navigation/stack';
import { RootStackParamList } from '../../App';

type HomeScreenNavigationProp = StackNavigationProp<RootStackParamList, 'Home'>;

export default function HomeScreen() {
  const { user } = useSnitchAuth();
  const [isListening, setIsListening] = useState(false);
  const navigation = useNavigation<HomeScreenNavigationProp>();

  const handleTrigger = useCallback(async () => {
    Alert.alert(
      'Prototype only',
      'Capture and agency submission are not wired yet. Snitch is not 911. If someone is in danger, call 911 first.'
    );
  }, []);

  const toggleListening = useCallback(() => {
    if (isListening) {
      stopVoiceTrigger();
      setIsListening(false);
      return;
    }

    try {
      startVoiceTrigger({ onTrigger: handleTrigger });
      setIsListening(true);
    } catch {
      Alert.alert('Not implemented', 'Voice trigger is not implemented in this prototype.');
    }
  }, [handleTrigger, isListening]);

  return (
    <SafeAreaView style={globalStyles.safeArea}>
      <View style={styles.container}>
        <View style={styles.header}>
          <Text style={styles.title}>Hi {user?.codename ?? 'Agent'}, ready to snitch?</Text>
          <CredScoreBadge score={0} level="low" />
        </View>
        <View style={styles.body}>
          <TriggerButton onTrigger={handleTrigger} label="Tap to Snitch" />
          <TriggerButton
            onTrigger={toggleListening}
            label={isListening ? 'Listening…' : 'Enable Voice Trigger'}
            disabled={false}
          />
          
          <View style={styles.navButtons}>
             <TriggerButton onTrigger={() => navigation.navigate('History')} label="History" />
             <TriggerButton onTrigger={() => navigation.navigate('IncidentRecording')} label="Record Incident" />
             <TriggerButton onTrigger={() => navigation.navigate('EvidenceUpload')} label="Upload Evidence" />
             <TriggerButton onTrigger={() => navigation.navigate('RewardDashboard')} label="Rewards" />
             <TriggerButton onTrigger={() => navigation.navigate('Settings')} label="Settings" />
          </View>
        </View>
      </View>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    padding: 24,
    gap: 24
  },
  header: {
    gap: 16
  },
  title: {
    fontSize: 24,
    fontWeight: '700',
    color: COLORS.text
  },
  body: {
    gap: 16
  },
  navButtons: {
    marginTop: 20,
    gap: 10
  }
});
